# TCG Card Shop Simulator 3D — V4.0

Python 3.12+ recommended. On Windows, double-click `run_game.bat`, or run:

    python -m pip install -r requirements.txt
    python main.py

## 🎮 Nâng cấp V4.0 - PROFESSIONAL SIMULATION UPDATE (In Progress)

### ✅ HOÀN THÀNH - GIAI ĐOẠN 1 & 2

#### Giai đoạn 1: Core Systems ✅
- **Hệ thống Logging đầy đủ**: Log files tự động trong `logs/`, tracking errors, assets, transactions
- **Save/Load nâng cao**: 
  - Atomic write với backup (.bak)
  - Validation & error recovery
  - Lưu chính xác `shop_clock`, `day_ended`, `spawn_timer`
  - Migration tự động từ V3.0 → V4.0
- **Confirm Dialog**: Xác nhận khi New Game hoặc Return to Menu với unsaved changes
- **Closing Time Logic**: Khách hàng hoàn tất giao dịch hoặc refund khi đóng cửa
- **Asset Manager**: Quản lý tập trung models, textures, audio với cache và fallback
- **Inventory System**: Foundation cho warehouse và delivery orders

#### Giai đoạn 2: Đồ họa 3D ✅
- **Advanced Lighting**:
  - 9 point lights cục bộ (6 đèn trần + 3 đèn thả)
  - Time-of-day lighting cycle (8h → 21h)
  - Quality-aware: Low/Medium/High có khác biệt rõ ràng
- **Material System**:
  - MaterialLibrary với 8+ materials định nghĩa sẵn
  - Quality-aware texture loading
  - Cache & fallback
- **Model Loader**:
  - Support GLB/glTF/BAM formats
  - Auto-detect và fallback
  - Ready for custom character/furniture models

### 🚧 ĐANG TRIỂN KHAI
- Giai đoạn 3: Physical inventory & delivery
- Giai đoạn 4: Build Mode
- Giai đoạn 5: Employee system

### 📋 KẾ HOẠCH TIẾP THEO
- Giai đoạn 2: Nâng cấp đồ họa 3D với models chuyên nghiệp
- Giai đoạn 3: Physical inventory & delivery system
- Giai đoạn 4: Employee management
- Giai đoạn 5: Reputation & dynamic economy
- Giai đoạn 6: Quests & achievements

---

## Nâng cấp V3.0 (Base hiện tại)
- **HUD tối hiện đại**: Nền xanh đen bán trong suốt `RGBA(15, 23, 42, 230)` bo góc, tự thích ứng độ phân giải, 6 ô hotbar có icon & phím tắt, crosshair tinh tế với gợi ý tương tác theo khoảng cách.
- **Nội thất Modern Cozy 3D**: Sàn gỗ tự nhiên, thảm chào mừng & thảm đấu bài, tường kem kết hợp lam gỗ navy, poster TCG có artwork riêng, trần nhà có LED âm trần & đèn thả, mặt tiền kính trong suốt thật, biển hiệu phát sáng, biển OPEN/CLOSED động, vỉa hè & cây xanh bên ngoài.
- **Ánh sáng & Bóng đổ**: `DirectionalLight` + `AmbientLight` ấm, `lit_with_shadows_shader` cho thế giới 3D, hỗ trợ tùy chỉnh Low/Medium/High và bật/tắt Shadow.
- **Nhân vật NPC Stylized Low Poly**: Tạo hình nam/nữ đa dạng kiểu tóc, trang phục, phụ kiện; hỗ trợ nạp thêm `.glb/.gltf/.bam` từ `assets/models/characters/`; animation mượt (`Idle`, `Walk`, `Sit`, `Shopping`, `Checkout`), cầm sản phẩm khi thanh toán và tránh va chạm nhẹ.
- **PC Dashboard 7 danh mục**: Tổng quan, Nhập hàng, Quản lý kho, Quản lý giá bán, Nhân viên, Nâng cấp tiệm, và Thống kê với biểu đồ doanh thu/chi phí/lợi nhuận/khách theo ngày.
- **Album & Pack Opening**: 24 artwork thẻ bài riêng, lọc/tìm kiếm/sắp xếp, phóng to xem chi tiết, xé gói 3D, lật thẻ mượt, Foil shimmer, hiệu ứng particle Legendary.
- **Menu & Âm thanh**: Main Menu nền 3D, Pause Menu, Settings đầy đủ, nhạc nền cozy lo-fi & hiệu ứng âm thanh WAV tự sinh.
- **Tương thích Save**: Giữ nguyên format `tcg_save.json` và thời lượng 1 ngày kinh doanh = 20 phút.

## Phím điều khiển
`WASD` Di chuyển | `Chuột` Nhìn | `Tab` Máy tính | `B` Album | `F` Xé gói | `R` Nhập hàng / Thu hồi | `E/Q` Chỉnh giá | `T` Đổi loại pack | `N` Kết thúc ngày | `F5` Lưu game | `Esc` Menu

## 📊 V4.0 Technical Improvements
- **Robust Error Handling**: Không còn `except Exception: pass`, tất cả lỗi đều được log
- **Performance Logging**: Track FPS, entity count, memory usage
- **Data-driven Design**: Chuẩn bị cho mở rộng 100-150 thẻ bài
- **Modular Architecture**: Systems tách biệt rõ ràng (inventory, delivery, economy, reputation)

## 🐛 Bug Fixes V4.0
- ✅ Shop clock được lưu và restore chính xác
- ✅ Không làm mất sản phẩm trong giỏ NPC khi closing
- ✅ Atomic save với backup và recovery
- ✅ Confirm dialog cho destructive actions
- ⏳ Animation callback cleanup (pack UI)
- ⏳ NPC pathfinding improvements
- ⏳ Entity cleanup trong LightingManager

## 📝 Development Notes
- **Asset Status**: Chưa có models 3D chuyên nghiệp, đang sử dụng procedural geometry
- **Testing**: Đang xây dựng unit tests cho core systems
- **Performance Target**: 60 FPS với 10 NPCs, full lighting and shadows
- **Save Compatibility**: V4.0 tự động migrate saves từ V3.0

