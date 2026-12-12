# Dashboard 9 – Store Clustering Analysis (K-Means)
## 1. Phạm vi, mục tiêu
Phân khúc 1.115 cửa hàng theo đặc điểm hoạt động định lượng để đề xuất chiến lược theo nhóm. Đây là phân cụm không giám sát, không phải phân loại cửa hàng tốt/xấu và không thay thế Peer Benchmarking.
Kết quả tính cho toàn bộ giai đoạn 01/01/2013–31/07/2015; không tự thay đổi khi lọc Year trong dashboard cũ.

## 2. Kết quả đã chạy
- Input: 1.017.209 bản ghi; giữ 844.392 ngày mở cửa để tổng hợp theo Store.
- 4 đặc trưng: CustomersPerOpenDay, SalesPerCustomer, PromoSalesDifferencePct (tỷ lệ chênh lệch doanh thu/ngày promo so với non-promo), CompetitionDistance.
- Không đưa SalesPerOpenDay vào huấn luyện vì là tích của traffic và spending; giữ để đánh giá cụm sau huấn luyện.
- 3 cửa hàng thiếu khoảng cách: thay bằng trung vị 2.325 m riêng cho mô hình; cột CompetitionDistance gốc vẫn null. Cờ CompetitionDistanceMissing = 1. Khi loại ba dòng thiếu và chạy lại, ARI = 1 trên các cửa hàng chung.
- Log-transform (log(traffic), log(spending), log(1+promo difference), log(distance)), sau đó StandardScaler. K-Means random_state=42, n_init=30.
- Thử K=2..10, so sánh inertia (Elbow), Silhouette và độ ổn định qua 10 seed. K=2 có Silhouette cao nhất 0,3028. ARI trung bình qua seed = 1,0. Silhouette chỉ mức vừa phải, không phải độ chính xác 30,28%.
- PCA hai chiều giải thích 73,18% phương sai, chỉ dùng để minh họa. Mô hình phân cụm trên cả 4 đặc trưng chuẩn hóa.
- Báo cáo profile dùng trung vị theo cửa hàng, không phải tỷ lệ tổng chuỗi.
- Chênh lệch promo là so sánh quan sát, không kết luận khuyến mãi gây ra tăng trưởng.

## 3. Nhập dữ liệu vào Power BI
1. Save As file V16 thành V17; giải nén ZIP vào thư mục data/processed cố định.
2. Home > Get data > Text/CSV > chọn StoreCluster.csv > Transform Data. Đặt tên query StoreCluster.
3. Kiểu dữ liệu: Store, ClusterID, OpenDays, PromoDays, NonPromoDays, CompetitionDistanceMissing là Whole Number; các KPI, PCA1, PCA2, CompetitionDistance là Decimal Number; ClusterName, StoreType, Assortment là Text; AnalysisPeriodStart/End là Date. Định dạng PromoSalesDifferencePct thành Percentage (không nhân thêm 100).
4. Nhập tiếp KMeansEvaluation.csv (query KMeansEvaluation); K Whole Number, Inertia/Score Decimal Number, SelectedK Whole Number.
5. Nhập KMeansSummary.csv (query KMeansSummary) để làm card kết quả gốc. ClusterProfile.csv là bảng tham chiếu đối chiếu; không bắt buộc nhập vì profile có thể tính bằng measure.
6. Close & Apply. Trong Model view, nếu muốn liên kết StoreCluster với mô hình hiện có: DimStore[Store] (1) -> StoreCluster[Store] (*) với cardinality One-to-many và cross-filter Single, active. Dù StoreCluster hiện chỉ 1 dòng/store, đặt nó ở phía many để bộ lọc DimStore truyền tới StoreCluster một chiều. Không nối trực tiếp với FactDailyStoreSales. KMeansEvaluation và KMeansSummary để disconnected. Nếu Power BI tự tạo đường quan hệ khác, xóa riêng quan hệ tự tạo sai. Không sync slicer trang 9 với trang cũ. Không thêm Year slicer cho kết quả phân cụm toàn kỳ.
   Phương án đơn giản hơn: để StoreCluster disconnected và dùng toàn bộ trường từ chính nó ở trang 9; không ảnh hưởng 8 trang cũ. 
7. Tạo trang mới, đặt tên 9. Store Clustering Analysis.

## 4. Measures mới (có thể đặt Display Folder 09 - Clustering)
Tạo từng measure trong _Measures.
Cluster Store Count = DISTINCTCOUNT(StoreCluster[Store])

Selected K = MAX(KMeansSummary[SelectedK])

Selected Silhouette = MAX(KMeansSummary[SilhouetteScore])

Total Clustered Stores = MAX(KMeansSummary[Stores])

Cluster Median Traffic = MEDIAN(StoreCluster[CustomersPerOpenDay])

Cluster Median Spending = MEDIAN(StoreCluster[SalesPerCustomer])

Cluster Median Sales Day = MEDIAN(StoreCluster[SalesPerOpenDay])

Cluster Median Promo Difference = MEDIAN(StoreCluster[PromoSalesDifferencePct])

Cluster Median Competition Distance = MEDIAN(StoreCluster[CompetitionDistance])

Cluster Store Share = DIVIDE([Cluster Store Count], CALCULATE([Cluster Store Count], REMOVEFILTERS(StoreCluster[ClusterName], StoreCluster[ClusterID])))

Lưu ý: Selected K, Selected Silhouette, Total Clustered Stores cố định theo mô hình toàn bộ 1.115 cửa hàng; Cluster Store Count và profile có thể thay đổi theo filter store type/assortment. Nếu cần xóa mọi filter cho tỷ trọng toàn chuỗi, dùng mẫu số CALCULATE([Cluster Store Count], REMOVEFILTERS(StoreCluster), REMOVEFILTERS(DimStore)). Định dạng share và promo difference dạng %, Silhouette 3 chữ số thập phân.

## 5. Bố cục trang (như dashboard mẫu PNG)
- Header: STORE CLUSTERING ANALYSIS / K-Means · Full period Jan 2013–Jul 2015.
- Cards: Total Clustered Stores, Selected K, Selected Silhouette.
- Scatter chart: X axis StoreCluster[PCA1] (Don't summarize), Y axis PCA2 (Don't summarize), Legend ClusterName, Values/Details Store (mỗi điểm một cửa hàng). Nếu trục bắt buộc tổng hợp, chọn Average và Store vào Values/Details. Tooltip Store, CustomersPerOpenDay, SalesPerCustomer, SalesPerOpenDay, PromoSalesDifferencePct.
- Line chart Elbow: X axis KMeansEvaluation[K], Y axis Inertia, K categorical, sort ascending. Line chart Silhouette: X axis K, Y axis SilhouetteScore. Không dùng chung trục Y vì khác đơn vị. Dùng hai biểu đồ nhỏ hoặc chọn Silhouette là chính.
- Cluster Profile matrix: Rows ClusterName; Values Cluster Store Count, Cluster Store Share, Cluster Median Traffic, Cluster Median Spending, Cluster Median Sales Day, Cluster Median Promo Difference, Cluster Median Competition Distance.
- Store Detail table (tùy chọn): Store, ClusterName, StoreType, Assortment, CustomersPerOpenDay, SalesPerCustomer, SalesPerOpenDay.
- Hai textbox insight/action. Dùng tiếng Việt hoặc tiếng Anh thống nhất với báo cáo. Màu cụm C1 xanh navy, C2 teal. Không dùng màu đỏ/xanh như good/bad.

## 6. Insight và action
C1 – 735 cửa hàng (65,92%): trung vị 593,12 khách/ngày, 10,39 doanh thu/khách, 6.235,31 doanh thu/ngày; promo difference 42,34%; khoảng cách 4.375 m. Đề xuất: ưu tiên thử nghiệm thu hút khách, duy trì giá trị giỏ hàng. Dùng peer cụ thể trước khi quyết định từng cửa hàng.
C2 – 380 cửa hàng (34,08%): trung vị 936,89 khách/ngày, 7,85 doanh thu/khách, 7.274,62 doanh thu/ngày; promo difference 35,56%; khoảng cách 495 m. Đề xuất: thử nghiệm bán kèm/combo và cải thiện giá trị giỏ hàng; theo dõi cạnh tranh và chi phí.
Store 543 thuộc C1, Store 6 thuộc C2. Store 6 vẫn thiếu traffic so với peer tương đồng mặc dù nằm trong phân khúc traffic cao hơn xét toàn chuỗi. Hai phương pháp trả lời hai câu hỏi khác nhau; không dùng nhãn cụm thay thế diagnosis.

## 7. Tái lập thực nghiệm
Python: pip install pandas numpy scikit-learn threadpoolctl
python run_kmeans.py --train "path/to/train.csv" --store "path/to/store.csv" --output "output"
CSV kết quả có sẵn; không cần chạy lại để xây dashboard. Source Python phục vụ vấn đáp và tái lập.
