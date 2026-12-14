# TCG CARD SHOP SIMULATOR - V4.0 CHANGELOG

## V4.0 - PROFESSIONAL SIMULATION UPDATE (In Progress)

### 🎯 Mục tiêu nâng cấp
- **Hệ thống nhập hàng vật lý** với thùng carton, kho và placement thủ công
- **Thanh toán thủ công** tại quầy với scanner và POS
- **Build Mode** cho phép đặt/di chuyển nội thất và mở rộng cửa hàng
- **Nâng cấp NPC AI** với animation thực tế, pathfinding A* và FSM đầy đủ
- **Hệ thống nhân viên** quản lý nhiều nhân viên với AI độc lập
- **Danh tiếng & kinh tế** động với giá thị trường thực tế
- **Nhiệm vụ & Achievement** cho gameplay dài hạn
- **Đồ họa 3D chuyên nghiệp** với model, texture và lighting cao cấp
- **Data-driven card system** hỗ trợ 100-150 thẻ

---

## GIAI ĐOẠN 2: NÂNG CẤP ĐỒ HỌA 3D ✅

### 2.1 Advanced Lighting System ✅
- ✅ Tạo `core/lighting.py` improvements
  - Local point lights support
  - Time-of-day lighting cycle
  - Quality-aware light management
- ✅ Tích hợp vào `core/shop_builder.py`
  - 6 đèn LED âm trần với point lights
  - 3 đèn thả với point lights tập trung
  - Lighting theo giờ (8h → 21h)
- ✅ Lighting cycle:
  - Early morning (6-9h): Soft warm
  - Midday (9-15h): Bright neutral
  - Afternoon (15-18h): Golden hour
  - Evening (18-21h): Deep orange/purple
  - Night (21-6h): Dark blue

### 2.2 Material System ✅
- ✅ Tạo `core/material_system.py`
- ✅ MaterialConfig dataclass
- ✅ MaterialLibrary với materials định nghĩa sẵn:
  - Wood (floor, furniture)
  - Metal (steel dark, gold accent)
  - Walls (cream, navy)
  - Glass, Cardboard
- ✅ Quality-aware texture loading
- ✅ Fallback gracefully
- ✅ Cache system

### 2.3 Advanced Model Loader ✅
- ✅ Tạo `core/model_loader.py`
- ✅ Support GLB, glTF, BAM formats
- ✅ Character model loading với fallback
- ✅ Furniture model loading
- ✅ Model discovery & scanning
- ✅ Preload batch models
- ✅ Cache management

### 2.4 Integration ✅
- ✅ Time-of-day lighting trong game loop
- ✅ Point lights tự động disable ở Low quality
- ✅ Logging đầy đủ cho graphics systems

---

## GIAI ĐOẠN 1: SỬA LỖI & CẢI THIỆN NỀN TẢNG ✅

### 1.1 Hệ thống Logging & Error Handling
- ✅ Tạo `core/logger.py` với logging phân cấp
- ✅ Log tất cả lỗi load asset, shader, audio, save file
- ✅ Thay thế `except Exception: pass` bằng logging chi tiết
- ⏳ Thêm error recovery cho các lỗi không nghiêm trọng

### 1.2 Save/Load System Improvements
- ⏳ Atomic write với file backup (.bak)
- ⏳ Validation dữ liệu đầu vào JSON
- ⏳ Lưu và khôi phục `shop_clock` chính xác
- ⏳ Lưu trạng thái ngày kinh doanh (day_ended, spawn_timer)
- ⏳ Chống tính thuê/lương nhiều lần
- ⏳ Migration cho compatibility với save cũ

### 1.3 Gameplay Bug Fixes
- ⏳ Xác nhận khi New Game/Return to Menu chưa save
- ⏳ Khách hàng hoàn tất giao dịch trước khi đóng cửa
- ⏳ Không làm mất sản phẩm trong giỏ NPC
- ⏳ Hủy callback animation khi đóng Pack UI
- ⏳ Fix NPC stuck, collision và pathfinding
- ⏳ Giải phóng Entity đã destroy khỏi LightingManager

---

## GIAI ĐOẠN 2: NÂNG CẤP ĐỒ HỌA & MODEL 3D (Planning)

### 2.1 Asset Manager
- 📋 Tạo `core/asset_manager.py` quản lý tài nguyên
- 📋 Loader GLB/glTF/BAM models
- 📋 Cache và reuse textures, models, audio
- 📋 Fallback an toàn cho missing assets

### 2.2 Model 3D Integration
- 📋 Nhân vật NPC với rig/skeleton thực
- 📋 Animation: Idle, Walk, Browse, Pickup, Queue, Checkout, Sit
- 📋 Nội thất: Kệ, quầy, bàn, ghế, tủ kính cao cấp
- 📋 Thống nhất scale và collider

### 2.3 Lighting & Materials
- 📋 Ánh sáng cục bộ cho đèn trần, đèn treo
- 📋 Shader tương thích multi-light
- 📋 Normal map, roughness, metallic
- 📋 Chu kỳ ánh sáng theo thời gian (sáng → chiều → tối)
- 📋 3 mức đồ họa Low/Medium/High có khác biệt thực sự

---

## GIAI ĐOẠN 3: HỆ THỐNG INVENTORY & CHECKOUT (Planning)

### 3.1 Delivery System
- 📋 `systems/delivery_system.py`
- 📋 Đặt hàng → Thùng carton xuất hiện → Người chơi bê vào kho
- 📋 Mở thùng → Lấy sản phẩm → Đặt lên kệ
- 📋 Tracking đơn hàng, cảnh báo sắp hết hàng

### 3.2 Manual Checkout
- 📋 `systems/checkout_system.py` và `ui/checkout_ui.py`
- 📋 Camera phục vụ khách
- 📋 Quét mã vạch từng sản phẩm
- 📋 Tiền mặt/Thẻ
- 📋 Trả tiền thừa chính xác
- 📋 Tự động cho nhân viên thu ngân

---

## GIAI ĐOẠN 4: BUILD MODE & SHOP EXPANSION (Planning)

### 4.1 Build System
- 📋 `systems/build_system.py` và `ui/build_ui.py`
- 📋 Mua/đặt/di chuyển/xoay/bán nội thất
- 📋 Grid snapping, preview xanh/đỏ
- 📋 Mở rộng diện tích cửa hàng
- 📋 Lưu layout vào save file

---

## GIAI ĐOẠN 5: DANH TIẾNG & NHÂN VIÊN (Planning)

### 5.1 Reputation System
- 📋 `systems/reputation_system.py`
- 📋 Điểm danh tiếng 0-100
- 📋 Ảnh hưởng từ giá, chờ đợi, đa dạng sản phẩm, vệ sinh
- 📋 Tác động tới số khách và doanh thu

### 5.2 Employee System
- 📋 Cashier, Stocker, Cleaner, Warehouse Staff
- 📋 Thuê/sa thải/phân công nhiệm vụ
- 📋 AI nhân viên hoạt động trong thế giới game

---

## GIAI ĐOẠN 6: QUESTS & ECONOMY (Planning)

### 6.1 Quest System
- 📋 Tutorial, nhiệm vụ hằng ngày, achievement
- 📋 Mở khóa theo level
- 📋 Tracking tự động

### 6.2 Dynamic Economy
- 📋 `systems/economy_system.py`
- 📋 Giá thị trường biến động
- 📋 Lịch sử giá trên PC
- 📋 Cân bằng kinh tế

---

## Asset Requirements

### Models Needed:
- ❌ Character rigs với animations
- ❌ Furniture: Shelves, counters, tables, chairs, displays
- ❌ Props: Boxes, carts, vending machines
- ❌ Environment: Door, windows, decorations

### Textures Needed:
- ⚠️ Normal maps cho wood, metal, glass
- ⚠️ PBR materials (roughness, metallic)
- ✅ Existing: 24 card artworks, pack textures, icons

### Audio:
- ✅ All sound effects present

---

## Testing Progress

### Manual Tests:
- ⏳ Save/Load integrity
- ⏳ Day cycle & shop hours
- ⏳ NPC pathfinding
- ⏳ Transaction accuracy
- ⏳ Performance (target 60 FPS)

### Unit Tests:
- ❌ Not implemented yet
- 📋 Need: Gacha, Inventory, Economy, Checkout tests

---

## Notes

**Ưu tiên:**
1. Sửa lỗi nghiêm trọng trước
2. Cải thiện save/load
3. Logging đầy đủ
4. Asset manager
5. Từng hệ thống mới theo thứ tự

**Asset Status:**
- Chưa có model 3D chuyên nghiệp
- Cần tích hợp glTF loader
- Fallback vào procedural geometry
- Không tuyên bố "đã tích hợp" khi chưa có asset thực

**Tương thích:**
- Giữ nguyên format save hiện tại
- Migration tự động
- 20 phút = 1 ngày kinh doanh
- Tất cả chức năng cũ hoạt động bình thường

