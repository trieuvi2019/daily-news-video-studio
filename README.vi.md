# Daily News Video Studio

**Bảo Claude làm bản tin hôm nay, nhận về video hoàn chỉnh nằm đúng danh sách phát trên YouTube.** Plugin cho Claude Code: đọc các nguồn tin, viết lời bình có dẫn nguồn, tìm ảnh và cảnh quay được phép dùng lại, thêm giọng đọc, bản đồ, phụ đề, rồi tải lên mỗi chuyên mục một video.

[English](README.md)

<p align="center"><img src="docs/frames.jpg" width="820" alt="Bốn khung hình trong bản tin: bản đồ Ukraine, thẻ số liệu, thẻ trích dẫn và bản đồ dự báo thời tiết thế giới"></p>

> *"Làm bản tin thế giới và thời tiết hôm nay rồi đăng lên kênh."*

## Các chuyên mục có sẵn

| Chuyên mục | Nội dung | Danh sách phát |
|---|---|---|
| World | chính trị và chiến sự | World: Politics & Conflict |
| Sport | kết quả, lịch đấu, chuyển nhượng | Sport |
| Weather | bão, thiên tai, dự báo 24 giờ các thành phố lớn | Weather & Climate |
| Showbiz | phim, nhạc, truyền hình | Showbiz & Culture |

Mỗi bản tin là một video 1920x1080 dài khoảng 2 đến 4 phút, có giọng đọc, phụ đề, mốc thời gian, ảnh bìa và phần mô tả dẫn link từng nguồn tin, ghi công từng tấm ảnh. Chuyên mục, nguồn tin, màu sắc, giọng đọc và ngôn ngữ đều nằm trong một tệp `config.json`. Bạn có thể thêm chuyên mục hoặc làm nhiều bản tin mỗi ngày.

## Cài đặt

Trong Claude Code:

```
/plugin marketplace add trieuvi2019/daily-news-video-studio
/plugin install daily-news-video-studio@daily-news-studio
```

Hoặc chép thư mục `skills/daily-news-video` vào `~/.claude/skills/`.

Máy cần Python 3.10 trở lên. Sau đó, trong bất kỳ dự án nào, nhắn Claude: *"Thiết lập kênh tin tức hằng ngày trong thư mục này."* Claude sẽ kiểm tra máy, hỏi bạn trước khi cài [FFmpeg](https://ffmpeg.org/download.html) và giọng đọc (khoảng 340 MB, chạy ngay trên máy), rồi dẫn bạn đến video riêng tư đầu tiên. Muốn bản tin tiếng Việt thì nói thêm; cấu hình tiếng Việt có sẵn.

**Có nhiều kênh?** Mỗi kênh dùng một thư mục riêng. Các kênh dùng chung một bộ cài, còn cấu hình, đăng nhập và lịch sử tin thì tách riêng.

Để đăng video, bạn kết nối kênh một lần theo [hướng dẫn này](skills/daily-news-video/references/youtube-setup.md). Để chạy hằng ngày, xem [phần lên lịch](skills/daily-news-video/references/schedule.md).

## Giữ cho tin đúng

Claude làm phần biên tập. Sau đó một chương trình kiểm tra sẽ từ chối dựng video nếu có con số không nằm trong bài báo được dẫn, trích dẫn không đúng nguyên văn, câu chép lại của báo, tin có ít nguồn hơn mức quy định, hoặc chưa ai xem và chọn ảnh. Cách này bắt được các lỗi thường gặp chứ không phải mọi lỗi, nên bạn hãy xem lại trước khi để công khai.

## Hình ảnh và bản quyền

Plugin chỉ dùng tệp thuộc phạm vi công cộng hoặc có giấy phép CC0, CC BY, CC BY-SA từ Wikimedia Commons và NASA, có ghi công trên hình và trong mô tả. Ảnh tư liệu luôn có nhãn FILE. Plugin không lấy cảnh quay của các đài truyền hình hay kênh khác, vì ghi nguồn không làm việc đó hợp pháp và kênh sẽ bị đánh gậy bản quyền.

## Nên biết trước

- YouTube không trả tiền cho video làm hàng loạt, lặp lại. Hãy chọn tin kỹ và thêm góc nhìn riêng.
- Mặc định video tải lên ở chế độ riêng tư để bạn xem trước.

Mã nguồn theo giấy phép [MIT](LICENSE).
