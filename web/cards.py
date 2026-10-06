"""Asynchronous provider-backed Discord cards."""
import asyncio
import html
import os
import random
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit, parse_qs, quote
import aiohttp
import discord
import unicodedata
from .book_sources import search_community_books, title_matches
from db.database import (
    get_user_seen_media,
    record_user_seen_media,
    add_curated_resource,
    get_curated_resources,
    search_curated_resources,
    delete_curated_resource_by_id,
    delete_curated_resource_by_url,
    normalize_resource_search,
)


class MediaError(Exception):
    pass


NSFW_KEYWORDS = {
    '18+', 'nsfw', 'r18', 'r-18', 'hentai', 'ecchi', 'guro', 'erotica', 'adult', 'doujinshi',
    'r-rated', 'incest', 'snuff', 'smut', 'ahegao', 'shotacon', 'lolicon', 'milf', 'dilf', 'bdsm',
    'gore', 'lewd', 'anal', 'blowjob', 'paizuri', 'uncensored', 'lactation', 'sex', 'yaoi', 'yuri',
    'ntr', 'netorare', 'netori', 'futanari', 'rape', 'pregnant', 'pregnancy', 'tentacle', 'tentacles',
    'mindbreak', 'mind break', 'femdom', 'cheating', 'gangbang', 'creampie', 'bondage', 'sadism',
    'masochism', 'crossdressing', 'monster', 'drugs'
}

TMDB_GENRE_MAP = {
    'action': 28, 'hanhdong': 28, 'hành động': 28,
    'adventure': 12, 'phieuluu': 12, 'phiêu lưu': 12,
    'animation': 16, 'anime': 16, 'hoathinh': 16, 'hoạt hình': 16,
    'comedy': 35, 'hai': 35, 'hài': 35,
    'crime': 80, 'toipham': 80, 'tội phạm': 80,
    'documentary': 99, 'tailieu': 99, 'tài liệu': 99,
    'drama': 18, 'chinhkich': 18, 'tamly': 18, 'tâm lý': 18,
    'family': 10751, 'giadinh': 10751, 'gia đình': 10751,
    'fantasy': 14, 'phapthuat': 14, 'kyao': 14, 'kỳ ảo': 14,
    'history': 36, 'lichsu': 36, 'lịch sử': 36,
    'horror': 27, 'kinhdi': 27, 'kinh dị': 27,
    'music': 10402, 'amnhac': 10402, 'âm nhạc': 10402,
    'mystery': 9648, 'bian': 9648, 'bí ẩn': 9648,
    'romance': 10749, 'romatic': 10749, 'romantic': 10749, 'langman': 10749, 'lãng mạn': 10749, 'tinhcam': 10749,
    'sci-fi': 878, 'scifi': 878, 'khoahocvientuong': 878, 'vientuong': 878, 'viễn tưởng': 878,
    'thriller': 53, 'giatgan': 53, 'giật gân': 53,
    'war': 10752, 'chientranh': 10752, 'chiến tranh': 10752,
    'western': 37, 'vientay': 37, 'viễn tây': 37,
}

ANILIST_GENRES = {
    'action', 'adventure', 'comedy', 'drama', 'ecchi', 'fantasy', 'hentai', 'horror',
    'mahou shoujo', 'mecha', 'music', 'mystery', 'psychological', 'romance', 'sci-fi',
    'slice of life', 'sports', 'supernatural', 'thriller'
}

ANILIST_TAG_MAP = {
    'ntr': 'Netorare', 'netorare': 'Netorare', 'netori': 'Netori',
    'futanari': 'Futanari', 'bdsm': 'BDSM', 'bondage': 'BDSM',
    'guro': 'Gore', 'gore': 'Gore', 'blood': 'Gore',
    'rape': 'Rape', 'non-consensual': 'Rape', 'non consensual': 'Rape',
    'pregnant': 'Pregnancy', 'pregnancy': 'Pregnancy', 'male pregnancy': 'Male Pregnancy',
    'tentacle': 'Tentacles', 'tentacles': 'Tentacles',
    'mindbreak': 'Mind Break', 'mind break': 'Mind Break',
    'femdom': 'Femdom', 'cheating': 'Cheating',
    'incest': 'Incest', 'milf': 'MILF', 'dilf': 'DILF',
    'drugs': 'Drugs', 'ahegao': 'Ahegao',
    'monster': 'Monster Girls', 'monster girls': 'Monster Girls',
    'isekai': 'Isekai', 'reincarnation': 'Reincarnation',
    'harem': 'Harem', 'school': 'School', 'school life': 'School',
    'time travel': 'Time Travel', 'timetravel': 'Time Travel',
    'doujinshi': 'Doujinshi', 'doujin': 'Doujinshi',
    'shounen': 'Shounen', 'shonen': 'Shounen',
    'seinen': 'Seinen', 'shoujo': 'Shoujo', 'shojo': 'Shoujo',
    'josei': 'Josei', 'yuri': 'Yuri', 'yaoi': 'Yaoi',
    'vampire': 'Vampire', 'zombie': 'Zombies', 'zombies': 'Zombies',
    'survival': 'Survival', 'martial arts': 'Martial Arts',
    'crossdressing': 'Crossdressing', 'trap': 'Crossdressing',
    'yandere': 'Yandere', 'tsundere': 'Tsundere'
}

def detect_nsfw(query: str) -> bool:
    q = (query or '').lower()
    if any(k in q for k in ('18+', 'r-18', 'r18', 'nsfw')):
        return True
    tokens = [t.strip() for t in re.split(r'[-\s,/;]+', q) if t.strip()]
    return any(t in NSFW_KEYWORDS for t in tokens)

def parse_tags(query: str) -> list[str]:
    raw = (query or '').strip()
    cleaned = re.sub(r'^(random|ngau\s*nhien)\s*', '', raw, flags=re.I).strip()
    if not cleaned:
        return []
    # Nếu toàn bộ chuỗi khớp với thể loại đã biết
    cl = cleaned.lower()
    if cl in TMDB_GENRE_MAP or cl in ANILIST_GENRES or cl in ANILIST_TAG_MAP:
        return [cleaned]

    if ',' in cleaned or ';' in cleaned:
        parts = re.split(r'[,;]+', cleaned)
    elif '-' in cleaned:
        parts = cleaned.split('-')
    else:
        # Kiểm tra xem có cụm từ thể loại ghép 2 chữ nào nằm trong chuỗi không
        multi_word_candidates = [
            'khoa hoc vien tuong', 'khoa học viễn tưởng', 'vien tuong', 'viễn tưởng',
            'hanh dong', 'hành động', 'phieu luu', 'phiêu lưu', 'hoat hinh', 'hoạt hình',
            'toi pham', 'tội phạm', 'tai lieu', 'tài liệu', 'chinh kich', 'chính kịch',
            'tam ly', 'tâm lý', 'gia dinh', 'gia đình', 'ky ao', 'kỳ ảo', 'phap thuat', 'pháp thuật',
            'lich su', 'lịch sử', 'kinh di', 'kinh dị', 'am nhac', 'âm nhạc', 'bi an', 'bí ẩn',
            'lang man', 'lãng mạn', 'tinh cam', 'tình cảm', 'chien tranh', 'chiến tranh',
            'vien tay', 'viễn tây', 'slice of life', 'mahou shoujo', 'martial arts',
            'time travel', 'monster girls'
        ]
        matched_multi = None
        for cand in multi_word_candidates:
            if cand in cl:
                matched_multi = cand
                break
        if matched_multi:
            remaining = cl.replace(matched_multi, '').strip()
            parts = [matched_multi] + remaining.split()
        else:
            parts = cleaned.split()
    ignored = {'random', 'ngau', 'nhien', 'ngaunhien', 'top', 'search', 'find', 'manga', 'movie', 'book', 'books', 'movies', '18+', 'r18', 'r-18', 'nsfw'}
    return [p.strip() for p in parts if p.strip() and p.lower().strip() not in ignored]


def text(value, limit=1000):
    return discord.utils.escape_markdown(html.unescape(re.sub('<[^>]*>', '', str(value or 'Chưa có thông tin'))))[:limit]


def link(view, label, url):
    if url and len(url) < 2000 and urlsplit(url).scheme in ('https', 'http') and urlsplit(url).hostname:
        view.add_item(discord.ui.Button(label=label, url=url))


def _slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("đ", "d").replace("Đ", "d")
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"[-\s]+", "-", s).strip("-")


async def resolve_manga_read_links(
    titles: list[str],
    guild_id: str | int | None = None
) -> list[tuple[str, str]]:
    """
    Quét kho server để tìm kiếm hoặc tạo link đọc truyện tương ứng
    (NetTruyen, TruyenQQ, MangaDex, hoặc bất kỳ trang web nào server đã add).
    """
    read_links = []
    seen_labels = set()
    primary_title = next((t for t in titles if t), "")
    primary_slug = _slugify(primary_title)

    # 1. Quét kho curated_resources của Server
    resources = await get_curated_resources(guild_id, kind='manga', limit=25)
    for r in resources:
        r_title = r.get("title", "")
        r_url = r.get("url", "")
        r_domain = (r.get("domain") or "").lower()

        # TH1: Khớp chính xác tên truyện mà user đã lưu link cụ thể
        if any(_slugify(t) in _slugify(r_title) or _slugify(r_title) in _slugify(t) for t in titles if t):
            label = "Đọc truyện" if "web" in r_domain else (r_domain.split('.')[0].capitalize())
            if label not in seen_labels:
                read_links.append((label, r_url))
                seen_labels.add(label)
            continue

        # TH2: Server đã thêm domain nền tảng đọc (như nettruyen14s.com, truyenqq, cuutruyen...)
        if "nettruyen" in r_domain:
            target_url = f"https://{r_domain}/manga/{primary_slug}" if primary_slug else r_url
            if "NetTruyen" not in seen_labels:
                read_links.append(("NetTruyen", target_url))
                seen_labels.add("NetTruyen")
        elif "truyenqq" in r_domain:
            target_url = f"https://{r_domain}/truyen-tranh/{primary_slug}" if primary_slug else r_url
            if "TruyenQQ" not in seen_labels:
                read_links.append(("TruyenQQ", target_url))
                seen_labels.add("TruyenQQ")
        elif "cuutruyen" in r_domain:
            target_url = f"https://{r_domain}/manga/{primary_slug}" if primary_slug else r_url
            if "CuuTruyen" not in seen_labels:
                read_links.append(("CuuTruyen", target_url))
                seen_labels.add("CuuTruyen")
        elif r_domain and "web" not in r_domain and "mangadex" not in r_domain and "anilist" not in r_domain:
            site_label = r_domain.split('.')[0].capitalize()
            if site_label not in seen_labels:
                read_links.append((site_label, f"https://www.google.com/search?q=site:{r_domain}+{quote(primary_title)}"))
                seen_labels.add(site_label)

    # 2. Đảm bảo luôn có nguồn MangaDex
    if "MangaDex" not in seen_labels:
        read_links.append(("MangaDex", f"https://mangadex.org/search?q={quote(primary_title)}"))
        seen_labels.add("MangaDex")

    return read_links


async def resolve_book_read_links(
    title: str,
    authors: str = "",
    doc: dict | None = None,
    guild_id: str | int | None = None
) -> list[tuple[str, str]]:
    """
    Quét kho server và siêu dữ liệu Open Library để tạo link đọc sách
    (Gutenberg, Internet Archive, Open Library, hoặc nguồn server đã add).
    """
    read_links = []
    seen_labels = set()
    doc = doc or {}

    # 1. Ưu tiên kiểm tra Internet Archive fulltext từ Open Library
    ia_list = doc.get("ia") or []
    if ia_list:
        read_links.append(("Đọc online", f"https://archive.org/details/{ia_list[0]}"))
        seen_labels.add("Đọc online")

    # 2. Quét kho curated_resources của Server
    resources = await get_curated_resources(guild_id, kind='book', limit=25)
    for r in resources:
        r_title = r.get("title", "")
        r_url = r.get("url", "")
        r_domain = (r.get("domain") or "").lower()

        # Khớp tựa sách
        if _slugify(title) in _slugify(r_title) or _slugify(r_title) in _slugify(title):
            label = "Gutenberg" if "gutenberg" in r_domain else ("Đọc sách" if "web" in r_domain else r_domain.split('.')[0].capitalize())
            if label not in seen_labels:
                read_links.append((label, r_url))
                seen_labels.add(label)
        elif "gutenberg" in r_domain and "Gutenberg" not in seen_labels:
            read_links.append(("Gutenberg", f"https://www.gutenberg.org/ebooks/search/?query={quote(title)}"))
            seen_labels.add("Gutenberg")

    # 3. Open Library work link
    work_key = doc.get("key")
    if work_key and "Open Library" not in seen_labels:
        read_links.append(("Open Library", f"https://openlibrary.org{work_key}"))
        seen_labels.add("Open Library")

    return read_links


async def fetch(session, url, **kwargs):
    async with session.get(url, **kwargs) as r:
        if r.status in (401, 403):
            raise MediaError('Nguồn dữ liệu từ chối truy cập. Chủ bot cần kiểm tra API key/quyền truy cập.')
        if r.status == 429:
            raise MediaError('Nguồn dữ liệu đang giới hạn lượt truy cập. Hãy thử lại sau.')
        r.raise_for_status()
        return await r.json()


async def tmdb(session, path, **params):
    token = os.getenv('TMDB_READ_ACCESS_TOKEN', '').strip()
    key = os.getenv('TMDB_API_KEY', '').strip()
    if not token and not key:
        raise MediaError('Chủ bot cần thêm TMDB_READ_ACCESS_TOKEN vào .env và khởi động lại để bật thẻ phim.')
    if not token:
        params['api_key'] = key
    return await fetch(session, 'https://api.themoviedb.org/3/' + path,
        params={'language': 'vi-VN', **params}, headers={'Authorization': 'Bearer ' + token} if token else {})


def book_card(data):
    v = data.get('volumeInfo', {})
    url = v.get('previewLink') or v.get('infoLink')
    card = discord.Embed(title=text(v.get('title'), 250), color=0xD88BAC)
    for label, value in [('Tác giả', ', '.join(v.get('authors', []))), ('Số trang', v.get('pageCount')),
                         ('Thể loại', ', '.join(v.get('categories', []))), ('Xuất bản', v.get('publishedDate'))]:
        card.add_field(name=label, value=text(value), inline=False)
    if v.get('description'):
        card.add_field(name='Giới thiệu', value=text(v['description']), inline=False)
    cover = v.get('imageLinks', {}).get('thumbnail')
    if cover and cover.startswith(('http://', 'https://')):
        card.set_image(url=cover.replace('http://', 'https://', 1))
    card.set_footer(text='Nguồn: Google Books · Quyền đọc thử tùy nhà xuất bản')
    view = discord.ui.View(timeout=None)
    link(view, 'Đọc / xem sách', url)
    return card, view


def book_title_matches(query, title):
    return title_matches(query, title)


async def book_source_search_links(guild_id, query):
    """Offer searches on saved domains without claiming a book was found there."""
    sources = await get_curated_resources(guild_id, kind='book', limit=1000)
    domains = set()
    results = []
    for source in sources:
        domain = urlsplit(source.get('url', '')).hostname
        if not domain or domain in domains:
            continue
        domains.add(domain)
        results.append((f'Tìm: {domain}'[:80],
                        f'https://www.google.com/search?q={quote("site:" + domain + " " + query)}'))
        if len(results) == 5:
            break
    return results


async def book(session, query, guild_id=None, is_nsfw=False):
    if query.startswith(('http://', 'https://')):
        return await openlibrary_book(session, query, guild_id, is_nsfw)
    title_query = re.split(r'\s+by\s+', query.strip(), maxsplit=1, flags=re.I)[0]
    community, library = await asyncio.gather(
        search_community_books(session, title_query, guild_id),
        asyncio.wait_for(openlibrary_book(session, query, guild_id, is_nsfw), timeout=10),
        return_exceptions=True,
    )
    if isinstance(library, Exception):
        card = discord.Embed(title=text(f'Tìm kiếm sách: {query}', 250),
                             description='Open Library tạm thời không phản hồi.', color=0x5865F2)
        view = discord.ui.View(timeout=None)
    else:
        card, view = library
    if isinstance(community, Exception):
        card.add_field(name='Nguồn cộng đồng', value='Tạm thời chưa tra cứu được. Hãy thử lại sau.', inline=False)
        return card, view
    results = [r for r in community.results if is_nsfw or not detect_nsfw(r['title'] + ' ' + r['url'])]
    if results:
        # Show actual source results, including different editions, rather than guessing one.
        library_url = next((b.url for b in view.children if b.label == 'Open Library'), None)
        card = discord.Embed(title=text(f'Kết quả sách: {query}', 250), color=0x57F287)
        view = discord.ui.View(timeout=None)
        for index, result in enumerate(results[:5], 1):
            card.add_field(name=text(f'{index}. {result["title"]}', 250),
                           value=text(result['domain']), inline=False)
            link(view, f'{index}. Mở {result["domain"]}'[:80], result['url'])
        if library_url:
            link(view, 'Open Library', library_url)
        card.set_footer(text='Nguồn cộng đồng · Kết quả khớp tên từ link đã lưu và chỉ mục web')
    if community.status == 'not_configured':
        card.add_field(name='Nguồn cộng đồng',
                       value='Đã kiểm tra link lưu sẵn. Tìm sách mới trên các website cộng đồng chưa được bật; quản trị viên cần cấu hình dịch vụ tìm kiếm.', inline=False)
    elif community.status == 'partial':
        card.add_field(name='Nguồn cộng đồng', value='Một số nguồn tìm kiếm chưa phản hồi. Kết quả có thể chưa đầy đủ.', inline=False)
    elif community.domains and not results:
        card.add_field(name='Nguồn cộng đồng', value='Chưa tìm thấy kết quả khớp tên trong chỉ mục các website đã thêm.', inline=False)
    return card, view


async def openlibrary_book(session, query, guild_id=None, is_nsfw=False):
    if query.startswith(('http://', 'https://')):
        card = discord.Embed(title='Mở link liên kết sách', description=text(query), color=0xD88BAC)
        view = discord.ui.View(timeout=None)
        link(view, 'Link', query)
        return card, view

    clean_query = query.strip()
    author_part = ""
    title_part = clean_query
    by_match = re.split(r'\s+by\s+', clean_query, maxsplit=1, flags=re.I)
    if len(by_match) == 2:
        title_part, author_part = by_match[0].strip(), by_match[1].strip()

    url = 'https://openlibrary.org/search.json'
    headers = {'User-Agent': 'XyalliaDiscordBot/1.0 (https://github.com/khoadepzaivl/bot_discord)'}

    docs = []
    # 1. Thử tìm với title & author nếu có "by"
    if author_part:
        try:
            data = await fetch(session, url, params={'title': title_part, 'author': author_part, 'limit': 5}, headers=headers)
            docs = [d for d in data.get('docs', []) if book_title_matches(title_part, d.get('title', ''))]
        except Exception:
            docs = []

    # 2. Nếu chưa có kết quả, tìm theo q=clean_query
    if not docs:
        try:
            data = await fetch(session, url, params={'q': clean_query, 'limit': 5}, headers=headers)
            docs = [d for d in data.get('docs', []) if book_title_matches(title_part, d.get('title', ''))]
        except Exception:
            docs = []

    # 3. Nếu vẫn chưa có và title_part khác clean_query, thử tìm theo title_part
    if not docs and title_part != clean_query:
        try:
            data = await fetch(session, url, params={'q': title_part, 'limit': 5}, headers=headers)
            docs = [d for d in data.get('docs', []) if book_title_matches(title_part, d.get('title', ''))]
        except Exception:
            docs = []

    if not docs:
        card_color = 0xED4245 if is_nsfw else 0x5865F2
        card = discord.Embed(
            title=text(f"Tìm kiếm sách: {clean_query}", 250),
            description="Chưa xác nhận được sách khớp tên trong kho server hoặc Open Library. Các nút bên dưới tìm đúng tên bạn nhập trên nguồn đã lưu và các dịch vụ tìm sách.",
            color=card_color
        )
        if is_nsfw:
            card.add_field(name="🔞 Riêng tư", value="`18+ Book` `Chỉ bạn thấy`", inline=True)
        footer_text = "Liên kết tìm kiếm · Chưa xác nhận kết quả sách"
        if is_nsfw:
            footer_text += " · 🔒 Chế độ riêng tư 18+"
        card.set_footer(text=footer_text)
        view = discord.ui.View(timeout=None)
        for label, source_url in await book_source_search_links(guild_id, clean_query):
            link(view, label, source_url)
        link(view, "Internet Archive", f"https://archive.org/search?query={quote(clean_query)}")
        link(view, "Google Books", f"https://www.google.com/search?tbm=bks&q={quote(clean_query)}")
        link(view, "Search", f"https://www.google.com/search?q={quote(clean_query + ' ebook pdf')}")
        return card, view

    # Exact title takes precedence over cover availability.
    b = next((doc for doc in docs if normalize_resource_search(doc.get('title', '')) == normalize_resource_search(title_part)), docs[0])
    title = b.get('title', query)
    authors = ', '.join(b.get('author_name', ["chưa rõ"]))
    year = b.get('first_publish_year', 'N/A')
    pages = b.get('number_of_pages_median')
    cover_id = b.get('cover_i')
    cover_edition = b.get('cover_edition_key')
    isbn_list = b.get('isbn') or []

    card_color = 0xED4245 if is_nsfw else 0x5865F2
    card = discord.Embed(title=text(title, 250), color=card_color)
    card.add_field(name="Tác giả", value=text(authors), inline=True)
    card.add_field(name="Năm xuất bản", value=text(year), inline=True)
    if pages:
        card.add_field(name="Số trang", value=f"{pages} trang", inline=True)
    if is_nsfw:
        card.add_field(name="🔞 Riêng tư", value="`18+ Book` `Chỉ bạn thấy`", inline=True)

    if cover_id:
        card.set_image(url=f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg")
    elif cover_edition:
        card.set_image(url=f"https://covers.openlibrary.org/b/olid/{cover_edition}-L.jpg")
    elif isbn_list:
        card.set_image(url=f"https://covers.openlibrary.org/b/isbn/{isbn_list[0]}-L.jpg")

    footer_text = "Nguồn: Open Library · Thư viện sách mở cộng đồng"
    if is_nsfw:
        footer_text += " · 🔒 Chế độ riêng tư 18+"
    card.set_footer(text=footer_text)

    view = discord.ui.View(timeout=None)
    read_buttons = await resolve_book_read_links(title, authors, b, guild_id)
    for lbl, u in read_buttons:
        link(view, lbl, u)
    for label, source_url in await book_source_search_links(guild_id, clean_query):
        link(view, label, source_url)
    link(view, "Search", f"https://www.google.com/search?q={quote(title + ' ' + authors + ' ebook')}")
    return card, view



class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}
        self._in_title = False
        self.title_text = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            prop = (a.get('property') or a.get('name') or '').lower()
            if prop:
                self.values[prop] = a.get('content', '')
        elif tag == 'title':
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and not self.title_text:
            self.title_text = data.strip()


async def fetch_url_metadata(session: aiohttp.ClientSession, url: str) -> dict:
    """Stream 64KB đầu tiên của HTML để trích xuất nhanh siêu dữ liệu OpenGraph/Twitter."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    domain = urlsplit(url).netloc or "web"
    is_nhentai = 'nhentai.net' in domain

    # Tối ưu đặc biệt cho Project Gutenberg: lấy tên sách và ảnh bìa từ trang thông tin chính
    gutenberg_match = re.search(r'gutenberg\.org/(?:cache/epub/|ebooks/)(\d+)', url)
    if gutenberg_match:
        ebook_id = gutenberg_match.group(1)
        ebook_page = f"https://www.gutenberg.org/ebooks/{ebook_id}"
        try:
            async with session.get(ebook_page, headers=headers, timeout=aiohttp.ClientTimeout(total=6)) as g_resp:
                if g_resp.status == 200:
                    g_text = await g_resp.text()
                    title_match = re.search(r'<title>(.*?)</title>', g_text, re.I)
                    clean_t = ""
                    if title_match:
                        clean_t = re.sub(r'\s*\|\s*Project Gutenberg.*$', '', title_match.group(1), flags=re.I).strip()
                    if clean_t:
                        return {
                            "title": clean_t[:200],
                            "image": f"https://www.gutenberg.org/cache/epub/{ebook_id}/pg{ebook_id}.cover.medium.jpg",
                            "description": f"Sách kinh điển từ Project Gutenberg (Ebook #{ebook_id}). Nhấn nút để mở trang đọc hoặc tải trực tiếp.",
                            "domain": "gutenberg.org",
                            "url": url,
                        }
        except Exception:
            pass

    try:
        async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            chunk = await resp.content.read(65536)
            html_text = chunk.decode("utf-8", errors="ignore")
            p = Metadata()
            p.feed(html_text)

            image = p.values.get("og:image") or p.values.get("twitter:image")
            if image and not image.startswith(("http://", "https://")):
                import urllib.parse
                image = urllib.parse.urljoin(url, image)

            desc = p.values.get("og:description") or p.values.get("description")
            raw_title = p.values.get("og:title") or p.title_text or ""

            if not raw_title or any(cf in raw_title for cf in ("Cloudflare", "Attention Required", "Just a moment")):
                slug = [s for s in urlsplit(url).path.split("/") if s]
                if is_nhentai and slug:
                    gallery_id = slug[-1]
                    try:
                        async with session.get(f"https://cin.guru/v/{gallery_id}", headers=headers, timeout=aiohttp.ClientTimeout(total=5)) as m_resp:
                            if m_resp.status == 200:
                                m_text = await m_resp.text()
                                m_title = re.search(r'<title>(.*?)</title>', m_text, re.I)
                                if m_title:
                                    raw_title = re.sub(r'\s*-\s*\d+\s+Pages.*$', '', m_title.group(1), flags=re.I).strip()
                                m_img = re.search(r'property=[\'"]og:image[\'"]\s+content=[\'"](.*?)[\'"]', m_text, re.I)
                                if m_img:
                                    image = m_img.group(1)
                    except Exception:
                        pass
                    if not raw_title:
                        raw_title = f"Doujinshi #{gallery_id} · nhentai"
                else:
                    raw_title = slug[-1].replace("-", " ").replace("_", " ").title() if slug else domain

            if not desc or "Cloudflare" in desc:
                if is_nhentai:
                    desc = f"Tác phẩm truyện Doujinshi 18+ từ {domain}. Nhấn nút bên dưới để mở và đọc trực tiếp."
                else:
                    desc = f"Liên kết tài nguyên từ {domain}"

            return {
                "title": raw_title.strip()[:200],
                "image": image,
                "description": desc.strip()[:400],
                "domain": domain,
                "url": url,
            }
    except Exception:
        slug = [s for s in urlsplit(url).path.split("/") if s]
        if is_nhentai and slug:
            gallery_id = slug[-1]
            title = None
            image = None
            try:
                async with session.get(f"https://cin.guru/v/{gallery_id}", headers=headers, timeout=aiohttp.ClientTimeout(total=5)) as m_resp:
                    if m_resp.status == 200:
                        m_text = await m_resp.text()
                        m_title = re.search(r'<title>(.*?)</title>', m_text, re.I)
                        if m_title:
                            title = re.sub(r'\s*-\s*\d+\s+Pages.*$', '', m_title.group(1), flags=re.I).strip()
                        m_img = re.search(r'property=[\'"]og:image[\'"]\s+content=[\'"](.*?)[\'"]', m_text, re.I)
                        if m_img:
                            image = m_img.group(1)
            except Exception:
                pass
            title = title or f"Doujinshi #{gallery_id} · nhentai"
            desc = f"Tác phẩm truyện Doujinshi 18+ từ {domain}. Nhấn nút bên dưới để mở và đọc trực tiếp."
        else:
            title = slug[-1].replace("-", " ").replace("_", " ").title() if slug else domain
            image = None
            desc = f"Liên kết tài nguyên từ {domain}"
        return {
            "title": title[:200],
            "image": image,
            "description": desc,
            "domain": domain,
            "url": url,
        }


def anilist_manga_card(data, is_random=False, rank=None, is_nsfw=False, custom_links: list[tuple[str, str]] | None = None):
    title_obj = data.get("title", {})
    title = title_obj.get("english") or title_obj.get("romaji") or "Manga"
    native_title = title_obj.get("native")
    title_display = f"{title} ({native_title})" if native_title else title
    if is_random:
        title_display = f"[Đề xuất] {title_display}"

    score = data.get("averageScore")
    if is_random and rank and score:
        score_str = f"⭐ {score/10:.1f}/10 (Hạng #{rank} thế giới)"
    elif score:
        score_str = f"⭐ {score/10:.1f}/10"
    else:
        score_str = "Chưa có đánh giá"

    status_map = {
        "FINISHED": "Đã hoàn thành",
        "RELEASING": "Đang phát hành",
        "NOT_YET_RELEASED": "Sắp ra mắt",
        "CANCELLED": "Đã hủy",
        "HIATUS": "Tạm ngưng",
    }
    status_vn = status_map.get(data.get("status"), data.get("status", "N/A"))
    chapters = data.get("chapters") or "Đang cập nhật"

    authors = [
        e["node"]["name"]["full"]
        for e in data.get("staff", {}).get("edges", [])
        if any(role in e.get("role", "") for role in ("Story", "Art", "Original Story"))
    ]
    author_str = ", ".join(authors) if authors else "Chưa rõ"

    raw_desc = data.get("description") or "Chưa có tóm tắt nội dung."
    clean_desc = re.sub(r'<[^>]+>', '', raw_desc).strip()

    cover_url = data.get("coverImage", {}).get("extraLarge") or data.get("coverImage", {}).get("large")
    banner_url = data.get("bannerImage")
    site_url = data.get("siteUrl", "")

    card_color = 0xED4245 if (is_nsfw or data.get("isAdult")) else 0xE74591
    is_adult = bool(data.get("isAdult") or "Hentai" in (data.get("genres") or []))
    genres = data.get("genres") or []

    # CASE 1: True Ephemeral Private Mode (user requested 18+ or pre-check made it ephemeral)
    if is_nsfw:
        card = discord.Embed(title=text(title_display, 250), url=site_url, color=0xED4245)
        card.add_field(name="Tác giả", value=text(author_str), inline=True)
        card.add_field(name="Đánh giá", value=score_str, inline=True)
        card.add_field(name="Trạng thái", value=status_vn, inline=True)
        card.add_field(name="Số chương", value=f"{chapters} chương" if isinstance(chapters, int) else chapters, inline=True)
        if genres:
            genre_badges = " ".join(f"`{g}`" for g in genres[:4])
            card.add_field(name="Thể loại", value=genre_badges, inline=True)
        card.add_field(name="🔞 Riêng tư", value="`18+ Adult` `Chỉ bạn thấy`", inline=True)
        card.add_field(name="Nội dung", value=text(clean_desc, 300) + "...", inline=False)
        if banner_url:
            card.set_image(url=banner_url)
            if cover_url:
                card.set_thumbnail(url=cover_url)
        elif cover_url:
            card.set_image(url=cover_url)
        card.set_footer(text="Nguồn: AniList · 🔒 Chế độ riêng tư 18+ (Chỉ bạn thấy)")

    # CASE 2: The content is Adult, BUT the message is PUBLIC (not ephemeral)
    # MUST CENSOR/HIDE THE EXPLICIT COVER IMAGE TO PROTECT THE PUBLIC CHANNEL!
    elif is_adult:
        card = discord.Embed(
            title=f"[Nội dung 18+ - Đã ẩn ảnh] {text(title_display, 220)}",
            url=site_url,
            color=0xED4245,
            description=(
                "⚠️ **Bộ truyện này chứa nội dung 18+ (Adult / Hentai).**\n"
                "Vì lệnh đang chạy ở chế độ công khai, hình ảnh đã tự động bị ẩn để bảo vệ kênh.\n\n"
                f"👉 Để xem đầy đủ bìa truyện và chi tiết ở chế độ riêng tư (chỉ bạn thấy), vui lòng gõ:\n"
                f"`/manga 18+ {title}`"
            )
        )
        card.add_field(name="Tác giả", value=text(author_str), inline=True)
        card.add_field(name="Đánh giá", value=score_str, inline=True)
        card.add_field(name="Trạng thái", value=status_vn, inline=True)
        card.add_field(name="Số chương", value=f"{chapters} chương" if isinstance(chapters, int) else chapters, inline=True)
        if genres:
            genre_badges = " ".join(f"`{g}`" for g in genres[:4])
            card.add_field(name="Thể loại", value=genre_badges, inline=True)
        card.set_footer(text="Nội dung 18+ đã được bảo vệ · Dùng /manga 18+ để xem riêng tư")

    # CASE 3: Normal SFW Public Manga Card
    else:
        card = discord.Embed(title=text(title_display, 250), url=site_url, color=0xE74591)
        card.add_field(name="Tác giả", value=text(author_str), inline=True)
        card.add_field(name="Đánh giá", value=score_str, inline=True)
        card.add_field(name="Trạng thái", value=status_vn, inline=True)
        card.add_field(name="Số chương", value=f"{chapters} chương" if isinstance(chapters, int) else chapters, inline=True)
        if genres:
            genre_badges = " ".join(f"`{g}`" for g in genres[:4])
            card.add_field(name="Thể loại", value=genre_badges, inline=True)
        card.add_field(name="Nội dung", value=text(clean_desc, 300) + "...", inline=False)
        if banner_url:
            card.set_image(url=banner_url)
            if cover_url:
                card.set_thumbnail(url=cover_url)
        elif cover_url:
            card.set_image(url=cover_url)
        card.set_footer(text="Nguồn: AniList · Đề xuất ngẫu nhiên" if is_random else "Nguồn: AniList · Dữ liệu Manga toàn cầu")

    view = discord.ui.View(timeout=None)
    if custom_links:
        for lbl, u in custom_links:
            link(view, lbl, u)
    else:
        link(view, "MangaDex", f"https://mangadex.org/search?q={quote(title)}")
    if site_url:
        link(view, "AniList", site_url)
    link(view, "Search", f"https://www.google.com/search?q={quote(title + ' manga doc online')}")
    return card, view


async def manga(session, query, guild_id=None, is_nsfw=False, prefetched_data=None):
    if query.startswith(('http://', 'https://')):
        card = discord.Embed(title="Mở liên kết truyện", description=text(query), color=0xE74591)
        view = discord.ui.View(timeout=None)
        link(view, "Mở trang truyện", query)
        return card, view

    search_term = query.strip()
    data = prefetched_data

    # --- NGUỒN 1: ANILIST (Chính - Có Banner và Poster nét) ---
    if not data:
        graphql_query = """
        query ($search: String) {
          Media (search: $search, type: MANGA) {
            id
            title { romaji english native }
            description(asHtml: false)
            coverImage { extraLarge large }
            bannerImage
            averageScore
            status
            chapters
            genres
            isAdult
            staff (perPage: 6, sort: RELEVANCE) {
              edges {
                role
                node { name { full } }
              }
            }
            siteUrl
          }
        }
        """
        url_anilist = "https://graphql.anilist.co"
        headers_anilist = {"Content-Type": "application/json", "User-Agent": "XyalliaDiscordBot/1.0"}
        payload = {"query": graphql_query, "variables": {"search": search_term}}
        try:
            async with session.post(url_anilist, json=payload, headers=headers_anilist) as resp:
                if resp.status == 200:
                    res_json = await resp.json()
                    media = res_json.get("data", {}).get("Media")
                    if media:
                        data = media
                elif resp.status != 404:
                    print(f"[AniList] Cảnh báo status: {resp.status}")
        except Exception as e:
            print(f"[AniList] Lỗi mạng: {e}")

    # Nếu AniList tìm thấy -> Dựng thẻ AniList với các link đọc tùy chỉnh
    if data:
        t_obj = data.get("title", {})
        candidates = [t_obj.get("english"), t_obj.get("romaji"), t_obj.get("native"), search_term]
        custom_links = await resolve_manga_read_links(candidates, guild_id=guild_id)
        return anilist_manga_card(data, is_nsfw=is_nsfw, custom_links=custom_links)

    # --- NGUỒN 2: DỰ PHÒNG QUA KITSU NẾU ANILIST KHÔNG THẤY ---
    try:
        import urllib.parse
        url_kitsu = f"https://kitsu.io/api/edge/manga?filter[text]={urllib.parse.quote(search_term)}&page[limit]=1"
        headers_kitsu = {"User-Agent": "XyalliaDiscordBot/1.0", "Accept": "application/vnd.api+json"}
        data_kitsu = await fetch(session, url_kitsu, headers=headers_kitsu)
        items = data_kitsu.get("data", [])
        if items:
            m = items[0].get("attributes", {})
            title = m.get("canonicalTitle") or query
            
            # Kiểm tra độ khớp để tránh Kitsu trả về manga không liên quan khi không tìm thấy
            from difflib import SequenceMatcher
            q_norm = search_term.lower()
            t_norm = title.lower()
            q_words = [w for w in re.split(r'\W+', q_norm) if len(w) > 2]
            matched_words = [w for w in q_words if w in t_norm]
            is_relevant = (
                len(q_words) <= 2 or
                len(matched_words) >= max(2, len(q_words) * 0.5) or
                SequenceMatcher(None, q_norm, t_norm).ratio() >= 0.6
            )
            
            if is_relevant:
                synopsis = m.get("synopsis") or "Chưa có mô tả nội dung."
                rating = m.get("averageRating")
                score_str = f"⭐ {float(rating)/10:.1f}/10" if rating else "Chưa có đánh giá"
                status_raw = m.get("status", "N/A")
                status_vn = "Đang phát hành" if status_raw == "current" else ("Đã hoàn thành" if status_raw == "finished" else status_raw)
                chapters = m.get("chapterCount") or "Đang cập nhật"
                slug = m.get("slug", "")
                poster = m.get("posterImage", {}).get("large") or m.get("posterImage", {}).get("original") or m.get("posterImage", {}).get("medium")
                cover = m.get("coverImage", {}).get("large") or m.get("coverImage", {}).get("original")

                card_color = 0xED4245 if is_nsfw else 0xE74591
                card = discord.Embed(title=text(title, 250), color=card_color)
                card.add_field(name="Đánh giá", value=score_str, inline=True)
                card.add_field(name="Trạng thái", value=status_vn, inline=True)
                card.add_field(name="Số chương", value=str(chapters), inline=True)
                if is_nsfw:
                    card.add_field(name="🔞 Riêng tư", value="`18+ Adult` `Chỉ bạn thấy`", inline=True)
                card.add_field(name="Nội dung", value=text(synopsis, 350) + "...", inline=False)
                
                if cover:
                    card.set_image(url=cover)
                    if poster:
                        card.set_thumbnail(url=poster)
                elif poster:
                    card.set_image(url=poster)
                    
                footer_text = "Nguồn: Kitsu (Dự phòng) · Dữ liệu Manga toàn cầu"
                if is_nsfw:
                    footer_text += " · 🔒 Chế độ riêng tư 18+"
                card.set_footer(text=footer_text)

                view = discord.ui.View(timeout=None)
                custom_links = await resolve_manga_read_links([title, search_term], guild_id=guild_id)
                if custom_links:
                    for lbl, u in custom_links:
                        link(view, lbl, u)
                else:
                    link(view, "MangaDex", f"https://mangadex.org/search?q={quote(title)}")
                if slug:
                    link(view, "Kitsu", f"https://kitsu.io/manga/{slug}")
                link(view, "Search", f"https://www.google.com/search?q={quote(title + ' manga doc online')}")
                return card, view
    except Exception as e:
        print(f"[Kitsu] Lỗi dự phòng: {e}")

    # Nếu cả 2 nguồn đều không có -> Trả về thẻ tìm kiếm dự phòng Google & MangaDex
    card_color = 0xED4245 if is_nsfw else 0xE74591
    card = discord.Embed(
        title=text(f"Tìm kiếm Manga: {query}", 250),
        description="AniList & Kitsu chưa có sẵn bộ truyện này trong cơ sở dữ liệu. Bạn có thể tìm đọc trực tiếp trên MangaDex hoặc Google.",
        color=card_color
    )
    if is_nsfw:
        card.add_field(name="🔞 Riêng tư", value="`18+ Adult` `Chỉ bạn thấy`", inline=True)
    footer_text = "Nguồn: Google Search (AniList & Kitsu không có dữ liệu)"
    if is_nsfw:
        footer_text += " · 🔒 Chế độ riêng tư 18+"
    card.set_footer(text=footer_text)
    view = discord.ui.View(timeout=None)
    custom_links = await resolve_manga_read_links([query, search_term], guild_id=guild_id)
    if custom_links:
        for lbl, u in custom_links:
            link(view, lbl, u)
    else:
        link(view, "MangaDex", f"https://mangadex.org/search?q={quote(query)}")
    link(view, "Google", f"https://www.google.com/search?q={quote(query + ' manga doc online')}")
    link(view, "Search", f"https://www.google.com/search?q={quote(query)}")
    return card, view


class MovieView(discord.ui.View):
    def __init__(self, movie_id, owner):
        super().__init__(timeout=600)
        self.movie_id, self.owner = movie_id, owner

    @discord.ui.button(label='Gợi ý', style=discord.ButtonStyle.primary)
    async def recommendations(self, interaction, button):
        if interaction.user.id != self.owner:
            return await interaction.response.send_message('Dùng /movie để tạo gợi ý của bạn.', ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                data = await tmdb(session, f'movie/{self.movie_id}/recommendations')
            items = [m for m in data.get('results', []) if not m.get('adult')][:5]
            result = '\n'.join(f"[{text(m.get('title'), 150)}](https://www.themoviedb.org/movie/{int(m['id'])})" for m in items)
            await interaction.followup.send(result or 'Chưa có gợi ý từ nguồn dữ liệu.', ephemeral=True)
        except (MediaError, aiohttp.ClientError, asyncio.TimeoutError):
            await interaction.followup.send('Chưa lấy được gợi ý. Hãy thử lại sau.', ephemeral=True)


async def resolve_movie_watch_link(data: dict, guild_id: str | int | None, search_query: str = "") -> tuple[str, str]:
    """Tìm link xem phim từ Kho Server trước, nếu không có sẽ tự tạo link trực tiếp tới Trạm Phim."""
    vn_title = data.get("title") or ""
    orig_title = data.get("original_title") or ""
    vn_slug = _slugify(vn_title)
    orig_slug = _slugify(orig_title)
    search_slug = _slugify(search_query)

    # 1. Ưu tiên tìm trong kho curated_resources của server
    candidates = [c for c in [search_query, vn_title, orig_title, vn_slug, orig_slug, search_slug] if c]
    for cand in candidates:
        matches = await search_curated_resources(guild_id, kind='movie', query=cand, limit=1)
        if matches:
            matched = matches[0]
            url = matched.get("url", "")
            domain = matched.get("domain", "")
            label = "Trạm Phim" if "tramphim.top" in url else (domain if domain and "web" not in domain else "Xem phim")
            return url, label

    # 2. Kiểm tra xem server có lưu domain xem phim nào khác không
    resources = await get_curated_resources(guild_id, kind='movie', limit=10)
    for r in resources:
        r_domain = (r.get("domain") or "").lower()
        if "tramphim" in r_domain:
            target_slug = vn_slug or orig_slug or search_slug
            if target_slug:
                return f"https://{r_domain}/phim/{target_slug}", "Trạm Phim"
        elif r_domain and "web" not in r_domain:
            target_title = vn_title or orig_title or search_query
            return f"https://www.google.com/search?q=site:{r_domain}+{quote(target_title)}", r_domain.split('.')[0].capitalize()

    # 3. Mặc định tự động tạo link trực tiếp tới Trạm Phim
    target_slug = vn_slug or orig_slug or search_slug
    if target_slug:
        return f"https://tramphim.top/phim/{target_slug}", "Trạm Phim"
    return f"https://tramphim.top/tim-kiem?q={quote(vn_title or orig_title or search_query)}", "Trạm Phim"


def movie_card(d, owner, watch_url: str | None = None, watch_label: str | None = None):
    movie_id = int(d['id'])
    date = d.get('release_date', '')
    url = f'https://www.themoviedb.org/movie/{movie_id}'
    card = discord.Embed(title=f"{text(d.get('title'), 220)} ({date[:4] or 'N/A'})", url=url, color=0xE74591)
    director = ', '.join(p['name'] for p in d.get('credits', {}).get('crew', []) if p.get('job') == 'Director')
    money = lambda n: f'${n:,}' if n else 'N/A'
    certificates = [r['certification'] for c in d.get('release_dates', {}).get('results', []) if c.get('iso_3166_1') == 'VN' for r in c.get('release_dates', []) if r.get('certification')]
    fields = [('Điểm TMDB', f"⭐ {d.get('vote_average', 0):.1f}/10 ({d.get('vote_count', 0)} lượt)"),
        ('Ngôn ngữ', d.get('original_language', '').upper()), ('Phân loại VN', next(iter(certificates), 'N/A')),
        ('Kinh phí', money(d.get('budget'))), ('Doanh thu', money(d.get('revenue'))),
        ('Thời lượng', f"{d['runtime']} phút" if d.get('runtime') else 'N/A'), ('Đạo diễn', director),
        ('Thể loại', ', '.join(g['name'] for g in d.get('genres', [])))]
    for label, value in fields:
        card.add_field(name=label, value=text(value), inline=True)
    card.add_field(name='Nội dung', value=text(d.get('overview')), inline=False)
    card.add_field(name='Ngày phát hành', value=date or 'N/A', inline=False)
    backdrop = d.get('backdrop_path')
    poster = d.get('poster_path')
    if backdrop:
        card.set_image(url='https://image.tmdb.org/t/p/w780' + backdrop)
        if poster:
            card.set_thumbnail(url='https://image.tmdb.org/t/p/w780' + poster)
    elif poster:
        card.set_image(url='https://image.tmdb.org/t/p/w780' + poster)
    card.set_footer(text='Nguồn: TMDB · This product uses the TMDB API but is not endorsed or certified by TMDB.')
    view = MovieView(movie_id, owner)
    video = next((v for v in d.get('videos', {}).get('results', []) if v.get('site') == 'YouTube' and v.get('type') == 'Trailer' and re.fullmatch(r'[\w-]+', v.get('key', ''))), None)
    if video:
        link(view, 'Trailer', 'https://www.youtube.com/watch?v=' + video['key'])
    if watch_url:
        link(view, watch_label or 'Trạm Phim', watch_url)
    link(view, 'TMDB', url)
    link(view, 'Search', f"https://www.google.com/search?q={quote(d.get('title', '') + ' xem phim vietsub')}")
    return card, view


async def random_manga(session, user_id=None, guild_id=None, tags=None, is_nsfw=False):
    """Lấy ngẫu nhiên Manga có chọn lọc theo tag, chống trùng lặp và bảo vệ 18+."""
    url = "https://graphql.anilist.co"
    headers = {"Content-Type": "application/json", "User-Agent": "XyalliaDiscordBot/1.0"}
    
    genre_in = []
    tag_in = []
    if tags:
        for t in tags:
            tl = t.lower()
            if tl in ANILIST_GENRES:
                genre_in.append(tl.title())
            elif tl in ANILIST_TAG_MAP:
                tag_in.append(ANILIST_TAG_MAP[tl])
            else:
                genre_in.append(t.title())

    ADULT_TAGS = {
        'Netorare', 'Netori', 'Hentai', 'Futanari', 'Gore', 'BDSM',
        'Rape', 'Pregnancy', 'Male Pregnancy', 'Tentacles', 'Mind Break',
        'Incest', 'Cheating', 'Femdom', 'MILF', 'DILF', 'Drugs', 'Ahegao'
    }
    if any(t in ADULT_TAGS for t in tag_in) or "Hentai" in genre_in:
        is_nsfw = True

    if is_nsfw and not genre_in and not tag_in:
        genre_in.append("Hentai")
    
    has_tag_filters = bool(genre_in or tag_in)
    if has_tag_filters:
        graphql_query = """
        query ($genres: [String], $tags: [String], $isAdult: Boolean, $page: Int) {
          Page (page: $page, perPage: 20) {
            media (genre_in: $genres, tag_in: $tags, isAdult: $isAdult, type: MANGA, sort: SCORE_DESC) {
              id
              title { romaji english native }
              description(asHtml: false)
              coverImage { extraLarge large }
              bannerImage
              averageScore
              status
              chapters
              genres
              isAdult
              staff (perPage: 6, sort: RELEVANCE) {
                edges {
                  role
                  node { name { full } }
                }
              }
              siteUrl
            }
          }
        }
        """
    else:
        graphql_query = """
        query ($isAdult: Boolean, $page: Int) {
          Page (page: $page, perPage: 20) {
            media (isAdult: $isAdult, type: MANGA, sort: SCORE_DESC) {
              id
              title { romaji english native }
              description(asHtml: false)
              coverImage { extraLarge large }
              bannerImage
              averageScore
              status
              chapters
              genres
              isAdult
              staff (perPage: 6, sort: RELEVANCE) {
                edges {
                  role
                  node { name { full } }
                }
              }
              siteUrl
            }
          }
        }
        """
    # Thử gọi AniList trước
    for page in [random.randint(1, 4), 1]:
        if has_tag_filters:
            payload = {
                "query": graphql_query,
                "variables": {
                    "genres": genre_in or None,
                    "tags": tag_in or None,
                    "isAdult": True if is_nsfw else False,
                    "page": page
                }
            }
        else:
            payload = {
                "query": graphql_query,
                "variables": {
                    "isAdult": True if is_nsfw else False,
                    "page": page
                }
            }
        try:
            async with session.post(url, json=payload, headers=headers) as resp:
                if resp.status == 200:
                    res_json = await resp.json()
                    items = res_json.get("data", {}).get("Page", {}).get("media", [])
                    if items:
                        seen_ids = await get_user_seen_media(user_id, 'manga') if user_id else set()
                        unseen = [m for m in items if str(m['id']) not in seen_ids]
                        chosen = random.choice(unseen if unseen else items)
                        if user_id:
                            await record_user_seen_media(user_id, 'manga', str(chosen['id']))
                        t_obj = chosen.get("title", {})
                        candidates = [t_obj.get("english"), t_obj.get("romaji"), t_obj.get("native")]
                        custom_links = await resolve_manga_read_links(candidates, guild_id=guild_id)
                        return anilist_manga_card(chosen, is_random=True, is_nsfw=is_nsfw, custom_links=custom_links)
        except Exception as e:
            print(f"[AniList Random] Lỗi: {e}")

    # Nếu tìm theo tổ hợp nhiều tag cùng lúc không ra -> Thử tìm từng tag lẻ
    if has_tag_filters and len(tag_in) > 1:
        for single_tag in tag_in:
            try:
                sub_card, sub_view = await random_manga(session, user_id=user_id, guild_id=guild_id, tags=[single_tag], is_nsfw=is_nsfw)
                if sub_card:
                    return sub_card, sub_view
            except Exception:
                pass

    # Nếu vẫn không ra hoặc chỉ có 1 tag:
    if has_tag_filters and is_nsfw:
        return await random_manga(session, user_id=user_id, guild_id=guild_id, tags=None, is_nsfw=True)

    if has_tag_filters:
        return await random_manga(session, user_id=user_id, guild_id=guild_id, tags=None, is_nsfw=False)

    # NGUỒN DỰ PHÒNG 2: KITSU (CHỈ DÀNH CHO SFW MANGA THÔNG THƯỜNG nếu AniList bị nghẽn mạng)
    if not is_nsfw:
        try:
            offset = random.randint(0, 4) * 10
            url_kitsu = f"https://kitsu.io/api/edge/manga?page[limit]=10&page[offset]={offset}&sort=-userCount"
            headers_kitsu = {"User-Agent": "XyalliaDiscordBot/1.0", "Accept": "application/vnd.api+json"}
            data_kitsu = await fetch(session, url_kitsu, headers=headers_kitsu)
            items_kitsu = data_kitsu.get("data", [])
            if items_kitsu:
                seen_ids = await get_user_seen_media(user_id, 'manga') if user_id else set()
                unseen = [m for m in items_kitsu if str(m.get("id")) not in seen_ids]
                chosen = random.choice(unseen if unseen else items_kitsu)
                m_id = str(chosen.get("id"))
                if user_id and m_id:
                    await record_user_seen_media(user_id, 'manga', m_id)

                attr = chosen.get("attributes", {})
                title = attr.get("canonicalTitle") or "Manga đề xuất"
                synopsis = attr.get("synopsis") or "Chưa có mô tả nội dung."
                rating = attr.get("averageRating")
                score_str = f"⭐ {float(rating)/10:.1f}/10" if rating else "Chưa có đánh giá"
                status_raw = attr.get("status", "N/A")
                status_vn = "Đang phát hành" if status_raw == "current" else ("Đã hoàn thành" if status_raw == "finished" else status_raw)
                chapters = attr.get("chapterCount") or "Đang cập nhật"
                slug = attr.get("slug", "")
                poster = attr.get("posterImage", {}).get("large") or attr.get("posterImage", {}).get("original")

                card = discord.Embed(title=f"[Đề xuất] {text(title, 250)}", color=0xE74591)
                card.add_field(name="Đánh giá", value=score_str, inline=True)
                card.add_field(name="Trạng thái", value=status_vn, inline=True)
                card.add_field(name="Số chương", value=str(chapters), inline=True)
                card.add_field(name="Nội dung", value=text(synopsis, 350) + "...", inline=False)
                if poster:
                    card.set_thumbnail(url=poster)
                card.set_footer(text="Nguồn: Kitsu (Dự phòng) · Đề xuất Manga ngẫu nhiên")

                view = discord.ui.View(timeout=None)
                custom_links = await resolve_manga_read_links([title], guild_id=guild_id)
                if custom_links:
                    for lbl, u in custom_links:
                        link(view, lbl, u)
                else:
                    link(view, "MangaDex", f"https://mangadex.org/search?q={quote(title)}")
                if slug:
                    link(view, "Kitsu", f"https://kitsu.io/manga/{slug}")
                link(view, "Search", f"https://www.google.com/search?q={quote(title + ' manga doc online')}")
                return card, view
        except Exception as ke:
            print(f"[Kitsu Random Fallback] Lỗi: {ke}")

    if is_nsfw:
        raise MediaError("Không tìm thấy bộ manga 18+ nào phù hợp với bộ tag này. Hãy thử tag khác!")
    raise MediaError("Không tìm thấy bộ manga nào phù hợp với bộ tag này. Hãy thử tag khác!")


async def random_movie(session, owner, guild_id=None, tags=None, is_nsfw=False):
    """Lấy ngẫu nhiên phim TMDB qua thác nước đa nguồn (Discover -> Popular -> Trending -> Top Rated)."""
    genre_ids = []
    if tags:
        for t in tags:
            tl = t.lower().strip()
            if tl in TMDB_GENRE_MAP:
                genre_ids.append(str(TMDB_GENRE_MAP[tl]))
    
    seen_ids = await get_user_seen_media(owner, 'movie') if owner else set()
    results = []

    # 1. Thử theo genre nếu có yêu cầu tag
    if genre_ids:
        for page in [random.randint(1, 5), 1]:
            try:
                top_data = await tmdb(
                    session,
                    "discover/movie",
                    with_genres=",".join(genre_ids),
                    sort_by="vote_average.desc",
                    **{"vote_count.gte": 15},
                    page=page,
                    include_adult="true" if is_nsfw else "false"
                )
                res = top_data.get("results", [])
                if res:
                    results = res
                    break
            except Exception:
                pass

    # 2. Nếu không có genre hoặc genre không ra kết quả -> Thác nước Popular / Trending / Top Rated / Now Playing
    if not results:
        fallback_endpoints = [
            ("movie/popular", {"page": random.randint(1, 10)}),
            ("trending/movie/week", {}),
            ("movie/top_rated", {"page": random.randint(1, 10)}),
            ("movie/now_playing", {"page": random.randint(1, 5)}),
        ]
        random.shuffle(fallback_endpoints)
        for ep, ep_params in fallback_endpoints:
            try:
                data = await tmdb(session, ep, **ep_params)
                res = [m for m in data.get("results", []) if (is_nsfw or not m.get("adult"))]
                if res:
                    results = res
                    break
            except Exception:
                continue

    # 3. Chỉ khi toàn bộ các endpoint TMDB đều không phản hồi thì mới báo lỗi
    if not results:
        raise MediaError("Máy chủ phim tạm thời không phản hồi. Hãy thử lại sau giây lát!")

    # 4. Lọc phim chưa xem: nếu đã xem hết danh sách thì chọn ngẫu nhiên trong results thay vì quăng lỗi!
    unseen = [m for m in results if str(m["id"]) not in seen_ids]
    chosen = random.choice(unseen if unseen else results)
    movie_id = int(chosen["id"])
    
    if owner:
        await record_user_seen_media(owner, 'movie', str(movie_id))
        
    data = await tmdb(session, f"movie/{movie_id}", append_to_response="credits,videos,release_dates", include_video_language="vi,en,null")
    watch_url, watch_label = await resolve_movie_watch_link(data, guild_id, data.get("title", ""))
    card, view = movie_card(data, owner, watch_url=watch_url, watch_label=watch_label)
    card.title = f"[Đề xuất] {card.title}"
    if is_nsfw:
        card.color = 0xED4245
        card.add_field(name="🔞 Riêng tư", value="`18+ Film` `Chỉ hiển thị cho bạn`", inline=True)
    return card, view


async def random_book(session, user_id=None, guild_id=None, tags=None, is_nsfw=False):
    """Lấy ngẫu nhiên sách Open Library theo tag/chủ đề kinh điển, chống trùng lặp."""
    seen_ids = await get_user_seen_media(user_id, 'book') if user_id else set()
    headers = {"User-Agent": "XyalliaDiscordBot/1.0 (https://github.com/khoadepzaivl/bot_discord)"}
    
    works = []
    subject_name = ""
    if tags:
        query_str = " ".join(tags)
        url = "https://openlibrary.org/search.json"
        try:
            data = await fetch(session, url, params={"q": query_str, "limit": 25, "sort": "rating"}, headers=headers)
            works = data.get("docs", [])
        except Exception:
            works = []
        subject_name = ", ".join(tags).title()
            
    if not works:
        subjects = [
            "classic_literature", "science_fiction", "philosophy", "history",
            "psychology", "fantasy", "mystery", "thriller", "romance", "biography",
            "art", "poetry", "adventure", "science", "drama"
        ]
        random.shuffle(subjects)
        for chosen_sub in subjects:
            url = f"https://openlibrary.org/subjects/{chosen_sub}.json"
            try:
                data = await fetch(session, url, params={"limit": 50}, headers=headers)
                w = data.get("works", [])
                if w:
                    works = w
                    subject_name = chosen_sub.replace("_", " ").title()
                    break
            except Exception:
                continue

    if not works:
        raise MediaError("Máy chủ sách tạm thời không phản hồi. Hãy thử lại sau giây lát!")
            
    unseen = [b for b in works if b.get("key") not in seen_ids]
    chosen = random.choice(unseen if unseen else works)
    
    title = chosen.get("title", "Sách đề xuất")
    if "author_name" in chosen:
        authors = ", ".join(chosen.get("author_name", ["Nhiều tác giả"]))
    else:
        authors = ", ".join(a.get("name", "") for a in chosen.get("authors", [])) or "Nhiều tác giả"
    year = chosen.get("first_publish_year", "N/A")
    cover_id = chosen.get("cover_i") or chosen.get("cover_id")
    work_key = chosen.get("key", "")

    if user_id and work_key:
        await record_user_seen_media(user_id, 'book', work_key)

    card = discord.Embed(title=text(f"[Đề xuất] {title}", 250), color=0x5865F2)
    card.add_field(name="Tác giả", value=text(authors), inline=True)
    card.add_field(name="Chủ đề", value=text(subject_name), inline=True)
    card.add_field(name="Năm xuất bản", value=text(str(year)), inline=True)
    cover_edition = chosen.get("cover_edition_key")
    isbn_list = chosen.get("isbn") or []
    if cover_id:
        card.set_image(url=f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg")
    elif cover_edition:
        card.set_image(url=f"https://covers.openlibrary.org/b/olid/{cover_edition}-L.jpg")
    elif isbn_list:
        card.set_image(url=f"https://covers.openlibrary.org/b/isbn/{isbn_list[0]}-L.jpg")
    card.set_footer(text="Nguồn: Open Library · Đề xuất sách tinh hoa")
    
    view = discord.ui.View(timeout=None)
    read_buttons = await resolve_book_read_links(title, authors, chosen, guild_id)
    for lbl, u in read_buttons:
        link(view, lbl, u)
    link(view, "Search", f"https://www.google.com/search?q={quote(title + ' ' + authors + ' ebook')}")
    return card, view


async def send_links(ctx, query=None, kind='stories', add_url=None, delete_target=None):
    # 0. Hỗ trợ tiền tố prefix command (nếu không dùng Slash command)
    if ctx.interaction is None and ctx.message:
        raw_msg = ctx.message.content.partition(' ')[2].strip()
        if not query and not add_url and not delete_target:
            query = raw_msg

    query = (query or '').strip()
    guild_id = getattr(ctx.guild, 'id', 0) if ctx.guild else 0
    kind_singular = 'movie' if kind == 'movies' else ('manga' if kind in ('stories', 'manga') else 'book')
    kind_label = 'Phim' if kind_singular == 'movie' else ('Truyện/Manga' if kind_singular == 'manga' else 'Sách/Tài liệu')

    # An empty /book opens the community library. Random books require an explicit query.
    if kind_singular == 'book' and not query and not add_url and not delete_target:
        query = 'list'

    # A. Xem danh sách kho tài nguyên cộng đồng của server: /book list hoặc /manga list
    if query and normalize_resource_search(query) in ('list', 'ds', 'danhsach', 'danh sach', 'kho'):
        resources = await get_curated_resources(guild_id, kind=kind_singular, limit=8)
        if not resources:
            card = discord.Embed(
                title=f"Kho {kind_label} cộng đồng của Server",
                description=(
                    f"Hiện tại chưa có tài nguyên {kind_label.lower()} nào trong kho của server.\n\n"
                    f"**Hãy là người đầu tiên đóng góp bằng cách gõ:**\n"
                    f"`/{kind_singular} add: [đường_link_uy_tín]`"
                ),
                color=0x5865F2
            )
            card.set_footer(text="Kho tri thức do cộng đồng server tuyển chọn và đóng góp")
            await ctx.send(embed=card, allowed_mentions=discord.AllowedMentions.none())
            return
            
        card = discord.Embed(
            title=f"Kho {kind_label} do Server đóng góp ({len(resources)} mục)",
            color=0x57F287
        )
        desc_lines = []
        view = discord.ui.View(timeout=None)
        for i, r in enumerate(resources, 1):
            t = text(r["title"], 60)
            u = r["url"]
            dom = r.get("domain", "")
            desc_lines.append(f"**{i}.** [{t}]({u}) — `{dom}`")
            if i <= 4:
                link(view, f"{i}. {t[:20]}", u)
                
        card.description = "\n".join(desc_lines)
        card.set_footer(text=f"Thêm: /{kind_singular} add: [link] · Xoá: /{kind_singular} delete: [số hoặc link]")
        await ctx.send(embed=card, view=view, allowed_mentions=discord.AllowedMentions.none())
        return

    # B. XÓA TÀI NGUYÊN KHỎI KHO: /manga delete: [stt/link] hoặc /manga listdelete [stt/link]
    if delete_target:
        target = delete_target.strip()
        resources = await get_curated_resources(guild_id, kind=kind_singular, limit=50)
        if not resources:
            card = discord.Embed(
                title=f"Kho {kind_label} của Server đang rỗng",
                description="Hiện tại không có mục nào trong kho để xoá.",
                color=0xED4245
            )
            await ctx.send(embed=card, ephemeral=True)
            return

        is_admin = bool(
            not ctx.guild
            or ctx.author.id == ctx.guild.owner_id
            or getattr(ctx.author.guild_permissions, 'administrator', False)
            or getattr(ctx.author.guild_permissions, 'manage_messages', False)
        )

        item_to_delete = None
        item_index = None

        if target.isdigit():
            idx = int(target)
            if 1 <= idx <= len(resources):
                item_to_delete = resources[idx - 1]
                item_index = idx
            else:
                await ctx.send(
                    f"❌ Số thứ tự `{idx}` không hợp lệ. Hiện kho chỉ có từ 1 đến {len(resources)} mục. Gõ `/{kind_singular} list` để xem lại danh sách.",
                    ephemeral=True
                )
                return
        else:
            raw_url_match = re.search(r'https?://[^\s]+', target)
            clean_target = (raw_url_match.group(0) if raw_url_match else target).strip()
            for i, r in enumerate(resources, 1):
                if clean_target.lower() in r['url'].lower() or r['url'].lower() in clean_target.lower() or clean_target.lower() in r['title'].lower():
                    item_to_delete = r
                    item_index = i
                    break

        if not item_to_delete:
            await ctx.send(
                f"❌ Không tìm thấy mục nào khớp với `{target}` trong kho {kind_label.lower()}. Hãy gõ `/{kind_singular} list` để kiểm tra số thứ tự hoặc link chính xác.",
                ephemeral=True
            )
            return

        contributor_id = str(item_to_delete.get("user_id", ""))
        if not is_admin and contributor_id != str(ctx.author.id):
            await ctx.send(
                f"❌ Bạn không thể xoá tài nguyên này vì nó do <@{contributor_id}> đóng góp. Chỉ người đóng góp hoặc Quản trị viên/Admin mới có quyền xoá.",
                ephemeral=True
            )
            return

        await delete_curated_resource_by_id(item_to_delete["id"], guild_id=guild_id)

        card = discord.Embed(
            title=f"🗑️ Đã xoá khỏi kho {kind_label}",
            description=(
                f"Đã xoá mục **#{item_index}. {text(item_to_delete['title'], 150)}**\n"
                f"Link: `{item_to_delete['url']}`\n\n"
                f"*Tài nguyên đã được gỡ bỏ hoàn toàn khỏi danh sách lưu trữ của server.*"
            ),
            color=0xED4245
        )
        card.set_footer(text=f"Dùng /{kind_singular} list để xem danh sách cập nhật mới nhất")
        await ctx.send(embed=card, allowed_mentions=discord.AllowedMentions.none())
        return

    # B. THÀNH VIÊN ĐÓNG GÓP LINK: CHỈ KHI DÙNG LỰA CHỌN 'add' (HOẶC GÕ add [link])
    if add_url:
        raw_url_match = re.search(r'https?://[^\s]+', add_url)
        target_url = raw_url_match.group(0) if raw_url_match else (add_url if add_url.startswith(('http://', 'https://')) else None)
        if not target_url:
            await ctx.send(
                f"Vui lòng cung cấp đường link hợp lệ. Ví dụ: `/{kind_singular} add: https://gutenberg.org/...`",
                ephemeral=True
            )
            return

        is_add_nsfw = (
            detect_nsfw(target_url)
            or any(k in target_url.lower() for k in (
                'nhentai', 'hentai', 'hanime', 'doujins', 'hitomi', 'e-hentai',
                'pururin', 'fakku', 'luscious', 'rule34', 'danbooru', 'gelbooru',
                'pornhub', 'xvideos', 'xhamster'
            ))
        )
        try:
            await ctx.defer(ephemeral=is_add_nsfw)
        except (discord.NotFound, discord.InteractionResponded):
            return
        except Exception:
            pass

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            meta = await fetch_url_metadata(session, target_url)
            await add_curated_resource(
                guild_id=guild_id,
                user_id=ctx.author.id,
                kind=kind_singular,
                title=meta["title"],
                url=target_url,
                image_url=meta.get("image"),
                description=meta.get("description"),
                domain=meta.get("domain", "")
            )

        card = discord.Embed(
            title=f"[Đã thêm vào kho {kind_label}] {text(meta['title'], 220)}",
            description=text(meta.get("description", "Không có mô tả nội dung."), 350),
            url=target_url,
            color=0xED4245 if is_add_nsfw else 0x57F287
        )
        card.add_field(name="Nguồn / Tên miền", value=f"`{meta.get('domain', 'web')}`", inline=True)
        card.add_field(name="Đóng góp bởi", value=f"<@{ctx.author.id}>", inline=True)
        if is_add_nsfw:
            card.add_field(name="🔞 Riêng tư", value="`18+ Adult Link` `Chỉ bạn thấy`", inline=True)
        if meta.get("image"):
            card.set_image(url=meta["image"])
        card.set_footer(text=f"Xem danh sách bằng /{kind_singular} list · Tuyển tập tài nguyên uy tín")
        
        view = discord.ui.View(timeout=None)
        link(view, "Mở trang web", target_url)
        await ctx.send(embed=card, view=view, allowed_mentions=discord.AllowedMentions.none(), ephemeral=is_add_nsfw)
        return

    # C. NGƯỜI DÙNG MUỐN COI / XEM THẺ TRUYỆN TỪ LINK: /manga [link]
    # TUYỆT ĐỐI KHÔNG TỰ Ý THÊM VÀO KHO TÀI NGUYÊN CHUNG CỦA SERVER!
    raw_url_match = re.search(r'https?://[^\s]+', query)
    if raw_url_match or query.startswith(('http://', 'https://')):
        target_url = raw_url_match.group(0) if raw_url_match else query.strip()
        is_url_nsfw = (
            detect_nsfw(query)
            or detect_nsfw(target_url)
            or any(k in target_url.lower() for k in (
                'nhentai', 'hentai', 'hanime', 'doujins', 'hitomi', 'e-hentai',
                'pururin', 'fakku', 'luscious', 'rule34', 'danbooru', 'gelbooru',
                'pornhub', 'xvideos', 'xhamster'
            ))
        )
        try:
            await ctx.defer(ephemeral=is_url_nsfw)
        except (discord.NotFound, discord.InteractionResponded):
            return
        except Exception:
            pass

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            meta = await fetch_url_metadata(session, target_url)

        if detect_nsfw(meta.get("title", "")) or detect_nsfw(meta.get("description", "")):
            is_url_nsfw = True

        card = discord.Embed(
            title=text(f"[Xem trước] {meta['title']}", 220),
            description=text(meta.get("description", "Không có mô tả nội dung."), 350),
            url=target_url,
            color=0xED4245 if is_url_nsfw else 0x5865F2
        )
        card.add_field(name="Nguồn / Tên miền", value=f"`{meta.get('domain', 'web')}`", inline=True)
        if is_url_nsfw:
            card.add_field(name="🔞 Riêng tư", value="`18+ Adult` `Chỉ bạn thấy`", inline=True)
        card.add_field(
            name="💡 Đóng góp",
            value=f"Dùng `/{kind_singular} add: {target_url}` nếu bạn muốn lưu vào kho chung của server.",
            inline=False
        )
        if meta.get("image"):
            card.set_image(url=meta["image"])
        footer_text = f"Nguồn: {meta.get('domain', 'web')} · Xem trước tài nguyên liên kết"
        if is_url_nsfw:
            footer_text += " · 🔒 Chế độ riêng tư 18+"
        card.set_footer(text=footer_text)

        view = discord.ui.View(timeout=None)
        link(view, "Đọc truyện / Mở link", target_url)
        await ctx.send(embed=card, view=view, allowed_mentions=discord.AllowedMentions.none(), ephemeral=is_url_nsfw)
        return

    is_nsfw = detect_nsfw(query)
    
    # 1. Tách chuỗi tìm kiếm sạch (loại bỏ tiền tố 18+, r18, nsfw nếu có)
    clean_search = re.sub(r'(?:\b18\+|\b[rR]-?18\b|\bnsfw\b)', '', query, flags=re.I).strip(' -:,;')
    
    # 2. Nhận diện lệnh Random
    # Chỉ coi là random khi:
    # - Không có query hoặc clean_search rỗng (vd: /manga 18+ hoặc /manga)
    # - Có chứa từ khóa 'random', 'ngau nhien', 'ngaunhien'
    words = [w for w in re.split(r'\s+', query.lower()) if w]
    has_random_kw = any(w in ('random', 'ngau', 'nhien', 'ngaunhien') for w in words)
    is_random = not query or not clean_search or has_random_kw
    
    # Nếu là random -> parse tags từ clean_search (loại bỏ các từ khóa random)
    tags = []
    if is_random and clean_search:
        tags = [t for t in parse_tags(clean_search) if t.lower() not in ('random', 'ngau', 'nhien', 'ngaunhien')]

    # Tiền kiểm tra nhanh cho Manga: Nếu người dùng không gõ 18+, kiểm tra AniList trong tối đa 1.0s
    # để bật chế độ riêng tư (ephemeral=True) ngay từ đầu, bảo vệ tuyệt đối không rò rỉ ảnh 18+ ra kênh!
    prefetched_manga_data = None
    if not is_nsfw and kind in ('stories', 'manga') and not is_random and clean_search:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=1.0)) as quick_session:
                q_payload = {
                    "query": """
                    query ($search: String) {
                      Media (search: $search, type: MANGA) {
                        id
                        title { romaji english native }
                        description(asHtml: false)
                        coverImage { extraLarge large }
                        bannerImage
                        averageScore
                        status
                        chapters
                        genres
                        isAdult
                        staff (perPage: 6, sort: RELEVANCE) {
                          edges { role node { name { full } } }
                        }
                        siteUrl
                      }
                    }
                    """,
                    "variables": {"search": clean_search}
                }
                async with quick_session.post("https://graphql.anilist.co", json=q_payload, headers={"Content-Type": "application/json", "User-Agent": "XyalliaDiscordBot/1.0"}) as q_resp:
                    if q_resp.status == 200:
                        q_json = await q_resp.json()
                        m_data = q_json.get("data", {}).get("Media")
                        if m_data:
                            prefetched_manga_data = m_data
                            if m_data.get("isAdult") or "Hentai" in (m_data.get("genres") or []):
                                is_nsfw = True
        except Exception:
            pass

    # 2.5 Ưu tiên tìm trong Kho tài nguyên do Server đóng góp (curated_resources)
    curated_match = None
    if clean_search and not is_random:
        matches = await search_curated_resources(guild_id, kind=kind_singular, query=clean_search, limit=1)
        if matches:
            curated_match = matches[0]
            if (
                detect_nsfw(curated_match.get("title", ""))
                or detect_nsfw(curated_match.get("description", ""))
                or detect_nsfw(curated_match.get("url", ""))
            ):
                is_nsfw = True

    # 3. Bảo vệ riêng tư 18+: Gọi defer với ephemeral=is_nsfw ngay lập tức (Bắt lỗi 10062 nếu interaction hết hạn)
    try:
        await ctx.defer(ephemeral=is_nsfw)
    except (discord.NotFound, discord.InteractionResponded):
        return
    except Exception as e:
        print(f"[Cards] Defer warning: {e}")

    # Trả về kết quả từ Kho Server nếu có
    if curated_match and kind_singular != 'book':
        card = discord.Embed(
            title=text(f"[Kho Server] {curated_match['title']}", 220),
            description=text(curated_match.get("description") or "Tài nguyên do thành viên server đóng góp.", 350),
            url=curated_match["url"],
            color=0xED4245 if is_nsfw else 0x57F287,
        )
        card.add_field(name="Nguồn / Tên miền", value=f"`{curated_match.get('domain', 'web')}`", inline=True)
        if curated_match.get("user_id"):
            card.add_field(name="Đóng góp bởi", value=f"<@{curated_match['user_id']}>", inline=True)
        if is_nsfw:
            card.add_field(name="🔞 Riêng tư", value="`18+ Adult` `Chỉ bạn thấy`", inline=True)
        if curated_match.get("image_url"):
            card.set_image(url=curated_match["image_url"])
        card.set_footer(text=f"Tài nguyên từ Kho {kind_label} của Server · Dùng /{kind_singular} list để xem tất cả")

        view = discord.ui.View(timeout=None)
        if kind_singular == 'movie':
            btn_label = "Trạm Phim" if "tramphim.top" in curated_match.get("url", "") else "Xem phim"
        elif kind_singular == 'manga':
            btn_label = "Đọc truyện"
        else:
            btn_label = "Đọc sách"
        link(view, btn_label, curated_match["url"])
        link(view, "Google", f"https://www.google.com/search?q={quote(curated_match['title'])}")
        await ctx.send(embed=card, view=view, allowed_mentions=discord.AllowedMentions.none(), ephemeral=is_nsfw)
        return
    
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
            if kind == 'movies':
                if is_random:
                    card, view = await random_movie(session, ctx.author.id, guild_id=guild_id, tags=tags, is_nsfw=is_nsfw)
                else:
                    result = await tmdb(session, 'search/movie', query=clean_search, include_adult='true' if is_nsfw else 'false')
                    if not result.get('results'):
                        card_color = 0xED4245 if is_nsfw else 0xE74591
                        card = discord.Embed(
                            title=text(f"Tìm kiếm phim: {clean_search}", 250),
                            description="TMDB chưa có sẵn bộ phim này trong cơ sở dữ liệu. Bạn có thể tìm kiếm xem phim trên Google hoặc Trạm Phim.",
                            color=card_color
                        )
                        if is_nsfw:
                            card.add_field(name="🔞 Riêng tư", value="`18+ Film` `Chỉ bạn thấy`", inline=True)
                        footer_text = "Nguồn: Google Search (TMDB không có dữ liệu)"
                        if is_nsfw:
                            footer_text += " · 🔒 Chế độ riêng tư 18+"
                        card.set_footer(text=footer_text)
                        view = discord.ui.View(timeout=None)
                        watch_url, watch_label = await resolve_movie_watch_link({'title': clean_search}, guild_id, clean_search)
                        if watch_url:
                            link(view, watch_label or "Trạm Phim", watch_url)
                        else:
                            link(view, "Trạm Phim", f"https://tramphim.top/tim-kiem?q={quote(clean_search)}")
                        link(view, "Google", f"https://www.google.com/search?q={quote(clean_search + ' xem phim vietsub')}")
                        link(view, "Search", f"https://www.google.com/search?q={quote(clean_search)}")
                    else:
                        data = await tmdb(session, f"movie/{int(result['results'][0]['id'])}", append_to_response='credits,videos,release_dates', include_video_language='vi,en,null')
                        watch_url, watch_label = await resolve_movie_watch_link(data, guild_id, clean_search)
                        card, view = movie_card(data, ctx.author.id, watch_url=watch_url, watch_label=watch_label)
                        if is_nsfw:
                            card.color = 0xED4245
                            card.add_field(name="🔞 Riêng tư", value="`18+ Film` `Chỉ bạn thấy`", inline=True)
            elif kind in ('stories', 'manga'):
                if is_random:
                    card, view = await random_manga(session, user_id=ctx.author.id, guild_id=guild_id, tags=tags, is_nsfw=is_nsfw)
                else:
                    card, view = await manga(session, clean_search, guild_id=guild_id, is_nsfw=is_nsfw, prefetched_data=prefetched_manga_data)
            else:
                if is_random:
                    card, view = await random_book(session, user_id=ctx.author.id, guild_id=guild_id, tags=tags, is_nsfw=is_nsfw)
                else:
                    card, view = await book(session, clean_search, guild_id=guild_id, is_nsfw=is_nsfw)
        await ctx.send(embed=card, view=view, allowed_mentions=discord.AllowedMentions.none(), ephemeral=is_nsfw)
    except (discord.NotFound, discord.InteractionResponded):
        pass
    except MediaError as e:
        await ctx.send(str(e), allowed_mentions=discord.AllowedMentions.none(), ephemeral=is_nsfw)
    except (aiohttp.ClientError, asyncio.TimeoutError):
        await ctx.send('Nguồn dữ liệu tạm thời không phản hồi. Hãy thử lại sau.', ephemeral=is_nsfw)
