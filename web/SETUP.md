# Thẻ tác phẩm

Các lệnh book/manga/movie dùng cards.py, không còn dùng links.py.

- book: Google Books, tên, tác giả, số trang, mô tả, bìa và nút đọc thử.
- manga (trước đây là story): tên truyện tìm trên Google Books; link Wattpad /story/ lấy metadata công khai.
  Wattpad có thể chặn hoặc yêu cầu đăng nhập. Bot báo lỗi rõ khi không lấy được dữ liệu.
- movie: TMDB, poster, ảnh nền, điểm, thời lượng, thể loại, đạo diễn, mô tả.

Thêm TMDB_READ_ACCESS_TOKEN vào .env và khởi động lại bot.
Lấy token tại https://www.themoviedb.org/settings/api — không gửi token lên Discord.
GOOGLE_BOOKS_API_KEY là tùy chọn để dùng quota Google Books của bạn.

Trailer chỉ hiện khi nguồn có trailer. Gợi ý phim dùng TMDB recommendations, nút tương tác
có hạn 10 phút. Nút URL vẫn mở được sau đó. Chưa có watchlist cá nhân hay thứ hạng SIMKL.
Không tự tìm Wattpad theo tên. Không tự lấy link Google Search.
Các request bất đồng bộ, timeout 15 giây, không chạy trong vòng đếm Study/Gym.
