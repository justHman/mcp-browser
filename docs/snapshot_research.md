user: đánh giá tool snapshot của 
mcp_browser_super_plan hiện tại, về tiêu chí:
1. đầy đủ thông tin 
2. tối ưu tokens
3. understand
4. điểm lợi điểm yếu
và cho tôi biết format mẫu 

gemini_3.1_pro:
Dưới đây là đánh giá chi tiết về tool `snapshot` của `mcp_browser_super_plan` dựa trên cấu trúc mã nguồn (cả Python lẫn Javascript) đang được triển khai:

### 1. Đầy đủ thông tin (Completeness of Information)
- **Mức độ:** **Trung bình - Khá**.
- **Chi tiết:**
  - **Điểm tốt:** Thu thập rất tốt các thuộc tính cốt lõi của một phần tử tương tác: `role` (vai trò), `name` (tên hiển thị/aria-label), `bounds` (tọa độ x, y, width, height), `value` (giá trị hiện tại), `checked` (trạng thái), và đặc biệt là tự động tạo ra một `selector` CSS hợp lệ để AI sử dụng sau này.
  - **Điểm thiếu hụt:** Như đã phân tích trước đó, nó hoàn toàn bỏ qua các thẻ chứa nội dung tĩnh (`p`, `h1-h6`, `div`). Hơn nữa, nó có giới hạn cứng: cắt ngắn chuỗi `text` và `html` ở 500 ký tự, và cắt `name` ở 160 ký tự. Điều này làm cho nó không phù hợp để đọc nội dung dài.

### 2. Tối ưu Tokens (Token Optimization)
- **Mức độ:** **Rất xuất sắc (Excellent)**.
- **Chi tiết:**
  - Thay vì ném toàn bộ cây DOM khổng lồ vào ngữ cảnh của AI, công cụ này làm phẳng (flatten) DOM thành một danh sách JSON.
  - **Giới hạn cứng (Hard Limits):** Chỉ lấy tối đa 120 nodes (`.slice(0, 120)`).
  - Lọc bỏ hoàn toàn các thẻ ẩn (`visibility: hidden`, `display: none`) hoặc có kích thước bằng 0 (`width=0`, `height=0`).
  - Lọc bỏ các thuộc tính rỗng (nếu `value` hoặc `checked` là `null`, nó sẽ không xuất hiện trong payload). Điều này giúp tiết kiệm một lượng token khổng lồ cho LLM.

### 3. Khả năng LLM thấu hiểu (Understandability)
- **Mức độ:** **Rất xuất sắc (Excellent)**.
- **Chi tiết:**
  - **Hệ thống tham chiếu (`ref`):** Mỗi node được gán một ID duy nhất vô cùng ngắn gọn (ví dụ: `@e0`, `@e1`). AI chỉ cần gọi `click(ref="@e1")` thay vì phải tự suy luận ra một CSS selector phức tạp.
  - **Phân loại vai trò (`role`):** Việc chuẩn hóa thành `button`, `textbox`, `checkbox`, `link` giúp AI hiểu ngay lập tức *hành động nào* có thể thực hiện trên phần tử đó.
  - **Đơn giản hóa không gian:** Thông tin `bounds` giúp AI hình dung được bố cục không gian (trên, dưới, trái, phải) của trang web một cách trực quan qua các con số.

### 4. Điểm lợi và Điểm yếu (Pros & Cons)
- **Điểm lợi (Pros):**
  - Siêu nhanh và cực kỳ tiết kiệm token.
  - Giảm thiểu tình trạng AI "ảo giác" (hallucination) khi tương tác, vì AI chỉ thấy những gì thực sự có thể click/nhập liệu trên màn hình.
  - Độ tin cậy cao trong các tác vụ điều khiển UI (điền form, đăng nhập, duyệt menu).

- **Điểm yếu (Cons):**
  - Bị "mù" nội dung tĩnh (Không thể dùng để crawl bài báo, trích xuất đoạn văn).
  - Giới hạn 120 nodes có nghĩa là trên một trang web phức tạp (như một bảng dashboard lớn), các phần tử tương tác ở cuối trang có thể bị mất khỏi snapshot.
  - Việc cắt chuỗi ở 500 ký tự (`slice(0, 500)`) sẽ làm hỏng dữ liệu nếu phần tử đó chứa đoạn text quan trọng dài hơn 500 ký tự.

---

### 5. Format mẫu trả về (Sample JSON Payload)

Dưới đây là cấu trúc dữ liệu thực tế mà `snapshot` trả về cho LLM:

```json
{
  "tab_id": "tab_0001",
  "url": "https://example.com/login",
  "source": "playwright",
  "nodes": [
    {
      "ref": "@e0",
      "role": "textbox",
      "name": "Email Address",
      "interactive": true,
      "bounds": {"x": 120, "y": 300, "width": 350, "height": 45},
      "value": "",
      "selector": "input[name=\"email\"]"
    },
    {
      "ref": "@e1",
      "role": "textbox",
      "name": "Password",
      "interactive": true,
      "bounds": {"x": 120, "y": 360, "width": 350, "height": 45},
      "value": "",
      "selector": "input[name=\"password\"]"
    },
    {
      "ref": "@e2",
      "role": "checkbox",
      "name": "Remember me",
      "interactive": true,
      "bounds": {"x": 120, "y": 420, "width": 20, "height": 20},
      "checked": false,
      "selector": "input[type=\"checkbox\"]"
    },
    {
      "ref": "@e3",
      "role": "button",
      "name": "Sign In",
      "interactive": true,
      "bounds": {"x": 120, "y": 480, "width": 100, "height": 40},
      "selector": "button"
    }
  ]
}
```

*Lưu ý: Tùy thuộc vào config (`schema`), đôi khi các thuộc tính mở rộng như `text` hoặc `html` (bị cắt ngắn) cũng được trả về để tăng thêm context cho AI nếu được yêu cầu.*

user: có solution gì cho điểm yếu

gemini_3.1_pro: Để giải quyết triệt để các điểm yếu của công cụ `snapshot`, chúng ta có thể tiếp cận theo hai hướng: **Sửa đổi mã nguồn (Dành cho Developer)** để tối ưu tool, và **Thay đổi chiến lược sử dụng (Dành cho AI Agent)** để "sống chung với lũ" nếu không muốn sửa code.

Dưới đây là các giải pháp cụ thể cho từng điểm yếu:

---

### 1. Điểm yếu: "Mù" nội dung tĩnh (Không thấy `<p>`, `<h1>`...)

**✅ Giải pháp 1 (Sửa code): Bổ sung Heuristic (Thuật toán phán đoán) vào `_SNAPSHOT_JS`**
Không nên ném bừa bãi mọi thẻ `<p>` hay `<div>` vào danh sách vì sẽ làm tràn mốc 120 nodes. Thay vào đó, hãy cập nhật script Javascript để chỉ chọn các khối văn bản **thực sự có ý nghĩa**:
- Thêm `h1, h2, h3` vào danh sách.
- Với thẻ `<p>` hoặc `<div>`, thêm logic: Chỉ lấy nếu phần tử đó chứa text có độ dài `> 30 ký tự` và không chứa quá nhiều thẻ con bên trong (để phân biệt đoạn văn bản thực sự với các container layout).

**✅ Giải pháp 2 (Sửa code): Tạo 2 tool riêng biệt (Tách biệt Hành động & Đọc hiểu)**
- Giữ nguyên tool `snapshot` hiện tại (để tối ưu cho hành động Click/Type).
- Viết thêm một tool mới tên là `read_content` (chuyên dùng thư viện như `Readability.js` hoặc Mozilla's Readability) để bóc tách bài viết, loại bỏ menu/footer và trả về Markdown.

**✅ Giải pháp 3 (Workflow AI): Dùng `get_text` làm bước đệm**
Cài đặt prompt cho LLM: *"Trước khi dùng `snapshot` để tìm nút bấm, hãy gọi `get_text` (không truyền tham số `ref`) để đọc `document.body.innerText` của toàn trang."* Bằng cách này, AI hiểu nội dung trang trước, sau đó mới nhìn vào snapshot để hành động.

---

### 2. Điểm yếu: Giới hạn 120 nodes làm mất phần tử ở cuối trang

**✅ Giải pháp 1 (Sửa code): Ưu tiên phần tử trong Viewport (Màn hình hiện tại)**
Sửa logic filter trong Javascript:
Thay vì lấy `candidates.slice(0, 120)`, hãy tính tọa độ của phần tử. Ưu tiên những phần tử nằm trong khung hình (Viewport) hiện tại. Những phần tử ở tít dưới cùng (chưa cuộn tới) thì bỏ qua.
```javascript
// Ý tưởng mã JS
candidates.sort((a, b) => {
   let aInView = (a.rect.y >= 0 && a.rect.y <= window.innerHeight) ? 0 : 1;
   let bInView = (b.rect.y >= 0 && b.rect.y <= window.innerHeight) ? 0 : 1;
   return aInView - bInView; // Ưu tiên những cái đang hiển thị
});
```

**✅ Giải pháp 2 (Workflow AI): Chiến thuật "Cuộn và Quét" (Scroll & Scan)**
Dạy AI rằng nếu nó không tìm thấy thứ cần tìm trong `snapshot`, nó phải gọi tool `scroll` (cuộn xuống), sau đó gọi `snapshot` một lần nữa. Đây là cách mô phỏng y hệt hành vi của người dùng thật.

---

### 3. Điểm yếu: Bị cắt cụt text ở 500 ký tự

**✅ Giải pháp 1 (Workflow AI): Chỉ dùng Snapshot như "Bản đồ", dùng Tool khác để "Khai thác"**
Giới hạn 500 ký tự trong payload của `snapshot` thực ra là một **Tính năng thiết kế tốt** để chống quá tải Token.
Giải pháp là **không sửa code**, mà hướng dẫn AI xử lý như sau:
1. Nhìn vào `snapshot` để xác định `@eX` là cái mình cần đọc.
2. Gọi tool `get_text` hoặc `get_html` và truyền `ref="@eX"` vào. 
*(Trong mã nguồn của bạn, tool `get_text` sẽ chạy lại JS để lấy trực tiếp `el.innerText` tươi mới nhất từ DOM thông qua selector, nên nó sẽ trả về 100% nội dung không bị cắt gọt).*

---

### Tóm tắt Khuyến nghị Kiến trúc (Architecture Recommendation)

Nếu bạn là người đang thiết kế hệ thống MCP Browser này, lời khuyên tốt nhất là:
👉 **Không nên phá vỡ sự tối ưu của `snapshot` hiện tại.** Nó đang làm rất tốt nhiệm vụ "Đôi mắt cơ học" cho AI.
👉 **Thay vào đó, hãy bổ sung một tool tên là `extract_article` hoặc `markdown_view`.** Tool này sẽ chuyển đổi toàn bộ DOM tĩnh thành Markdown (như cách mà trình duyệt Safari/Edge dùng chế độ Reader Mode). AI sẽ dùng chế độ này để thu thập Data, và dùng `snapshot` khi nó cần ra lệnh Click/Type.
