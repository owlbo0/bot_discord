# Liên kết sách, truyện và phim

Xyallia nạp các module này khi chạy `python main.py`.

- `!book tên sách` hoặc `/book query: tên sách`
- `!manga tên truyện` hoặc `/manga query: tên truyện` (đổi tên từ story; nguồn dữ liệu hiện chưa đổi).
- `!movie tên phim` tạo nút tìm phim, trailer và phim tương tự.
- Có thể thay tên bằng URL HTTP/HTTPS để tạo một nút mở chính URL đó.

Các lệnh hiện dùng cards.py để dựng thẻ dữ liệu thật:
- Sách/tên truyện: Google Books, tác giả, số trang, mô tả, bìa và một nút đọc thử.
- Link Wattpad /story/: metadata công khai, ảnh bìa và một nút đọc truyện.
  Không hỗ trợ tìm theo tên trên Wattpad; tên truyện tìm trên Google Books.
  Wattpad có thể chặn truy cập hoặc yêu cầu đăng nhập; bot sẽ báo không lấy được dữ liệu.
- Phim: TMDB, poster, ảnh nền, điểm, thời lượng, thể loại, đạo diễn và mô tả.
  Thêm TMDB_READ_ACCESS_TOKEN vào .env rồi khởi động lại bot. Lấy token tại
  https://www.themoviedb.org/settings/api (không gửi token trong Discord).
  Nút trailer chỉ hiện khi có trailer; nút gợi ý dùng dữ liệu recommendations của TMDB,
  dùng trong 10 phút sau khi tạo thẻ. Không có danh sách xem cá nhân hoặc thứ hạng SIMKL.
- GOOGLE_BOOKS_API_KEY là cấu hình tùy chọn để dùng quota Google Books của bạn.
Không gọi web trong vòng đếm giờ; mỗi request có timeout 15 giây.
Lỗi nạp một module này được ghi log và không ngăn nạp các module tùy chọn còn lại.
