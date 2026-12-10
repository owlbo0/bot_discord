"""Search the public web index within community-contributed book domains."""
import asyncio
import html
import ipaddress
import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit

import aiohttp

from db.database import connection, normalize_resource_search


def title_matches(query, title):
    query = normalize_resource_search(query)
    title = normalize_resource_search(title)
    return bool(query and title and f' {query} ' in f' {title} ')


def public_domain(url):
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').encode('idna').decode('ascii').lower()
        if parsed.scheme not in ('http', 'https') or parsed.username or parsed.password:
            return None
        if '.' not in host or not re.fullmatch(r'[a-z0-9.-]+', host):
            return None
        try:
            ipaddress.ip_address(host)
            return None
        except ValueError:
            pass
        if host.endswith(('.local', '.localhost', '.internal')):
            return None
        return host.removeprefix('www.')
    except (ValueError, UnicodeError):
        return None


@dataclass
class SourceSearch:
    results: list = field(default_factory=list)
    domains: list = field(default_factory=list)
    status: str = 'ok'


async def search_community_books(session, query, guild_id):
    # Read all saved sources in this server; a saved book URL also registers its domain.
    async with connection() as db:
        rows = await db.execute_fetchall(
            "SELECT title, url FROM curated_resources "
            "WHERE kind = 'book' AND (guild_id = ? OR guild_id = '0') ORDER BY id DESC",
            (str(guild_id or 0),),
        )
    report = SourceSearch()
    seen = set()
    for row in rows:
        domain = public_domain(row['url'])
        if not domain:
            continue
        if domain not in report.domains:
            report.domains.append(domain)
        if title_matches(query, row['title']) or title_matches(query, urlsplit(row['url']).path):
            if row['url'] not in seen:
                report.results.append({'title': row['title'], 'url': row['url'], 'domain': domain})
                seen.add(row['url'])
    if not report.domains:
        return report
    key = os.getenv('BRAVE_SEARCH_API_KEY', '').strip()
    if not key:
        report.status = 'not_configured'
        return report

    # Query domains together to limit API use; apply domain checks to every response.
    groups = [report.domains[i:i + 5] for i in range(0, len(report.domains), 5)]
    semaphore = asyncio.Semaphore(2)

    async def search_group(domains):
        async with semaphore:
            expression = ' OR '.join('site:' + domain for domain in domains)
            async with session.get(
                'https://api.search.brave.com/res/v1/web/search',
                params={'q': f'({expression}) "{query.replace(chr(34), " ")}"', 'count': 20},
                headers={'Accept': 'application/json', 'X-Subscription-Token': key},
                timeout=aiohttp.ClientTimeout(total=7),
            ) as response:
                response.raise_for_status()
                data = await response.json()
            return data.get('web', {}).get('results', [])

    tasks = [asyncio.create_task(search_group(group)) for group in groups]
    try:
        done, pending = await asyncio.wait(tasks, timeout=9)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    if pending:
        report.status = 'partial'
    # Preserve domain order rather than network completion order.
    for task in tasks:
        if task not in done:
            continue
        try:
            candidates = task.result()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            report.status = 'partial'
            continue
        for candidate in candidates:
            url = candidate.get('url', '')
            domain = public_domain(url)
            title = html.unescape(re.sub('<[^>]+>', '', candidate.get('title', '')))
            if not domain or not any(domain == d or domain.endswith('.' + d) for d in report.domains):
                continue
            # Snippet mentions alone must never turn an unrelated book into a match.
            if not title_matches(query, title):
                continue
            parsed = urlsplit(url)
            url = urlunsplit(parsed._replace(fragment=''))
            if url in seen or parsed.path in ('', '/'):
                continue
            seen.add(url)
            report.results.append({'title': title, 'url': url, 'domain': domain})
    return report
