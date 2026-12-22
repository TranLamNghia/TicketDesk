# Runbook vận hành TicketDesk (production)

Tài liệu dành cho người trực vận hành: làm gì, gõ lệnh nào, theo thứ tự nào.
Các mục deploy, rollback, backup/khôi phục database, giám sát và các sự cố trong mục 10 đã được thực hiện
thật trên production. Mục 7.4 (khôi phục `media/`), 8.3 (hết ổ đĩa) và 8.4 (Redis chết) đã diễn tập ngày
2026-12-22 (mục 7.5); riêng 8.3 chỉ diễn tập phần chẩn đoán, không cố ý làm đầy ổ. Mục 8.5 (migration lỗi)
vẫn là quy trình trên lý thuyết.

- Site: https://ticketdesk-tlnghia.duckdns.org
- Health check: https://ticketdesk-tlnghia.duckdns.org/healthz/ (`{"status": "ok"}` / HTTP 503 khi mất DB)
- Cập nhật lần cuối: 2026-12-17

---

## 1. Tổng quan hệ thống

```
                Internet
                   │  HTTPS 443 (HTTP 80 chuyển hướng sang HTTPS)
                   ▼
           Nginx (VM) ──► /static/, /media/attachments/: trả file trực tiếp
                   │  proxy_pass http://127.0.0.1:8000
                   ▼
      web (Gunicorn + Django) ─────────────┐  cache, giới hạn tần suất,
                   │                       │  đẩy task Celery (.delay)
                   │ SQL                   ▼
                   │           redis (DB 0: hàng đợi Celery, DB 1: cache)
                   │                 ▲                 │
                   │  beat ──────────┘                 │ lấy task
                   │  (đẩy task theo lịch)             ▼
                   │                             worker (Celery)
                   ▼                                   │ SQL
          db (PostgreSQL 16) ◄─────────────────────────┘
```

| Thành phần | Ở đâu |
|---|---|
| VM | Google Cloud `ticketdesk-vps`, user `deploy`, múi giờ `Asia/Ho_Chi_Minh` |
| Thư mục ứng dụng | `/srv/ticketdesk/` |
| Compose production | `/srv/ticketdesk/docker-compose.prod.yml` (CI chép từ `docker/docker-compose.prod.yml`) |
| Script vận hành | `/srv/ticketdesk/scripts/{deploy,backup,restore}.sh` (CI chép từ `scripts/`) |
| Biến môi trường, secret | `/srv/ticketdesk/.env` (chỉ có trên VM, **không** nằm trong git) |
| Dữ liệu PostgreSQL | Docker volume `ticketdesk_prod_postgres_data` |
| File đính kèm | `/srv/ticketdesk/media/` — Nginx chỉ phục vụ `/media/attachments/`; phần còn lại của `/media/` trả 404 vì file xuất Excel nằm ở gốc `media` với tên đoán được |
| Static | `/srv/ticketdesk/static/` (Nginx phục vụ trực tiếp qua `/static/`) |
| Cấu hình Nginx | `/etc/nginx/sites-available/` trên VM; sửa xong chạy `sudo nginx -t && sudo systemctl reload nginx` |
| Backup | `/srv/ticketdesk/backup/` + bản sao ngoài VM trên máy người vận hành |
| Image | `ghcr.io/tranlamnghia/ticketdesk:sha-<7 ký tự commit>` |
| Giám sát | Sentry (lỗi trong app) + UptimeRobot (`/healthz/` mỗi 5 phút) |

Cổng mở ra Internet: **chỉ 22, 80, 443** (firewall Google Cloud + `ufw`).
`db`, `redis` không publish cổng; `web` chỉ bind `127.0.0.1:8000`.

---

## 2. Bắt đầu một phiên làm việc trên VM

```bash
ssh -i ~/.ssh/ticketdesk_deploy deploy@<VM_IP>
cd /srv/ticketdesk
C="docker compose -f /srv/ticketdesk/docker-compose.prod.yml"
export IMAGE_TAG=$(docker inspect --format '{{.Config.Image}}' ticketdesk_prod-web-1 | sed 's/.*://')
echo "$C | $IMAGE_TAG"          # cả hai đều phải có giá trị
```

> **Luôn đặt `$C` và `IMAGE_TAG` trước khi gõ lệnh compose.**
> - `$C` rỗng → `$C exec web ...` thành `exec web ...` → `-bash: exec: web: not found`.
> - Thiếu `IMAGE_TAG` → compose dùng `:latest`, `up`/`--force-recreate` có thể chạy **nhầm image**.
> Các lệnh `exec`, `logs`, `ps`, `stop`, `start` không tạo container mới nên không bị ảnh hưởng bởi `IMAGE_TAG`.

---

## 3. Deploy

### 3.1. Tự động (cách chuẩn)

Merge PR vào `main` → GitHub Actions chạy `lint-and-test` → `build-and-push` → `deploy`
(khoảng 2–3 phút). Job `deploy`:

1. Chép `docker-compose.prod.yml` và `scripts/*.sh` lên VM (**ghi đè** bản trên VM).
2. Chạy `IMAGE_TAG=sha-<commit> HEALTHCHECK_URL=<vars.HEALTHCHECK_URL> scripts/deploy.sh`.
3. Các lần deploy xếp hàng tuần tự (`concurrency: deploy-production`).

Secrets/Variables trên GitHub: `VM_HOST`, `VM_USER`, `VM_SSH_KEY` (secret), `HEALTHCHECK_URL` (variable).

**Khóa SSH:** CI và người vận hành dùng hai khóa riêng, cùng đăng nhập user `deploy`.

| Khóa | Ghi chú trong `~/.ssh/authorized_keys` | Khóa riêng nằm ở |
|---|---|---|
| Người vận hành | `deploy` | `~/.ssh/ticketdesk_deploy` trên máy người vận hành |
| CI | `github-actions-ci@ticketdesk` | Chỉ trong secret `VM_SSH_KEY` (không giữ bản nào trên máy) |

- Xem các khóa đang được phép: `ssh-keygen -lf ~/.ssh/authorized_keys` trên VM.
- Thu hồi quyền của CI (lộ secret, repo bị xâm nhập): xóa dòng `github-actions-ci@ticketdesk` trong
  `authorized_keys`. Khóa người vận hành không bị ảnh hưởng.
- Thay khóa CI: `ssh-keygen -t ed25519 -N '' -C github-actions-ci@ticketdesk -f ticketdesk_ci` → thêm
  `ticketdesk_ci.pub` vào `authorized_keys` → dán `ticketdesk_ci` vào `VM_SSH_KEY` → Re-run job `deploy` → xóa dòng
  khóa cũ và file `ticketdesk_ci` trên máy.

### 3.2. Thủ công (khi CI hỏng hoặc cần deploy một tag cụ thể)

```bash
IMAGE_TAG=sha-xxxxxxx HEALTHCHECK_URL=https://ticketdesk-tlnghia.duckdns.org/healthz/ ./scripts/deploy.sh
```

`deploy.sh`: pull image → bật `db`, `redis` (chờ `db` healthy) → `backup.sh` → `migrate` → `collectstatic` → `up -d`
→ chờ `/healthz/` trả ok (thử lại mỗi 5 s, tối đa khoảng 1 phút).
- Backup lỗi thì deploy dừng trước `migrate`, bản cũ vẫn chạy. Chỉ khi backup không thể chạy (ví dụ hết ổ đĩa,
  mục 8.3) mới bỏ qua: `SKIP_BACKUP=1 IMAGE_TAG=... ./scripts/deploy.sh`.
Lấy mã commit: `git rev-parse --short=7 HEAD` trên `main`, hoặc tab Actions / GHCR Packages.

### 3.3. Kiểm tra sau deploy

```bash
$C ps --format '{{.Service}}  {{.Image}}  {{.Status}}'   # web/worker/beat cùng sha mới, db healthy
$C logs --tail=30 web worker
```

---

## 4. Rollback (đưa **code** về bản trước)

```bash
docker image ls ghcr.io/tranlamnghia/ticketdesk
IMAGE_TAG=sha-<bản cũ ổn định> HEALTHCHECK_URL=https://ticketdesk-tlnghia.duckdns.org/healthz/ ./scripts/deploy.sh
```

Hoặc trên GitHub: mở lần chạy CI cũ của `main` → **Re-run jobs**.

- Rollback **không đảo ngược migration**. Nếu bản mới có migration xoá/đổi cột, rollback image có thể
  làm code cũ hỏng → cân nhắc khôi phục DB (mục 7) — mất dữ liệu sau thời điểm backup.
- Sau rollback tay, lần merge `main` kế tiếp sẽ deploy lại code lỗi → phải **revert/sửa trên `main`**.
- Đã diễn tập ngày 2026-12-16: `sha-6e726da` → `sha-e7dc6a8` → `sha-6e726da`, mỗi lần dưới 1 phút.

---

## 5. Xem log

```bash
$C logs -f --tail=50 web worker      # theo dõi trực tiếp
$C logs --since=30m worker           # 30 phút gần nhất
$C logs web | grep -i error          # lọc lỗi
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log
tail /srv/ticketdesk/backup/backup.log   # kết quả cron backup
```

Giờ trong log container là **UTC**; giờ VM là **UTC+7**.

---

## 6. Giám sát và cảnh báo

| Công cụ | Phát hiện | Cảnh báo |
|---|---|---|
| Sentry (`SENTRY_DSN`, `SENTRY_ENVIRONMENT=production`) | Exception chưa bắt, Celery task lỗi, mọi `logger.error()` | Email khi có issue mới |
| UptimeRobot | Site không trả lời / trả 5xx (VM chết, Nginx chết, DB chết) | Email DOWN / UP |
| `/healthz/` | Django chạy và DB trả lời `SELECT 1` | Dùng bởi `deploy.sh`, `restore.sh` và UptimeRobot |

- sentry-sdk 3.x **không** tự biến `logger.error()` thành issue: `prod.py` phải có
  `LoggingIntegration(event_level=logging.ERROR)`.
- `data_collection` trong `prod.py` tắt gửi request body và lọc biến chứa mật khẩu/token.
- Gửi sự kiện thử:
  ```bash
  $C exec web python manage.py shell -c "import sentry_sdk; print(sentry_sdk.capture_message('Sentry test')); sentry_sdk.flush()"
  ```
  In ra event ID (32 ký tự hex) = đã gửi; in `None` = container không có `SENTRY_DSN`.

---

## 7. Backup và khôi phục

### 7.1. Backup

- **Tự động:** cron của user `deploy`, 03:00 mỗi ngày (`crontab -l`):
  ```
  0 3 * * * /srv/ticketdesk/scripts/backup.sh >> /srv/ticketdesk/backup/backup.log 2>&1
  ```
- **Thủ công:** `./scripts/backup.sh`
- **Mỗi lần deploy:** `deploy.sh` gọi `backup.sh` ngay trước `migrate` (mục 3.2).
- Kết quả: `backup/ticketdesk_YYYY-MM-DD_HHMMSS.dump` (pg_dump `-Fc`) + `backup/media_YYYY-MM-DD_HHMMSS.tgz`, quyền `600`, giữ 14 ngày.
- Tên file có giờ nên các lần backup trong cùng ngày (03:00, deploy, chạy tay) không ghi đè nhau.
- Kiểm tra một file dump còn đọc được:
  ```bash
  $C exec -T db pg_restore --list < backup/ticketdesk_YYYY-MM-DD_HHMMSS.dump | head -5
  ```

### 7.2. Bản sao ngoài VM (chạy trên máy người vận hành, không phải VM)

```bash
mkdir -p ~/ticketdesk_backups && chmod 700 ~/ticketdesk_backups
scp -i ~/.ssh/ticketdesk_deploy "deploy@<VM_IP>:/srv/ticketdesk/backup/*_YYYY-MM-DD_*" ~/ticketdesk_backups/
```

Khóa riêng SSH chỉ nằm trên máy người vận hành; **không** chép khóa riêng lên VM.

### 7.3. Khôi phục database

```bash
ls -lht backup/
./scripts/restore.sh backup/ticketdesk_YYYY-MM-DD_HHMMSS.dump
# hoặc bản mới nhất:
./scripts/restore.sh "$(ls -t backup/ticketdesk_*.dump | head -1)"
```

`restore.sh` tự động:
1. Lưu DB hiện tại vào `backup/pre_restore_<ngày_giờ>.dump` (lưới an toàn).
2. Dừng `web`, `worker`, `beat` (luôn bật lại khi script kết thúc, kể cả khi lỗi).
3. `pg_restore --clean --if-exists --no-owner --no-acl --single-transaction` → lỗi ở đâu cũng rollback toàn bộ.
4. Bật lại `web`, `worker`, `beat` rồi chờ `/healthz/` trả ok (tối đa khoảng 1 phút) mới báo hoàn tất.

- `502 Bad Gateway` trong lúc script đang chờ `/healthz/` là bình thường (Gunicorn đang khởi động).
- Khôi phục nhầm → chạy lại `restore.sh` với file `pre_restore_*.dump` mới nhất.
- Khôi phục là quyết định của **người vận hành**, không tự động hóa: mọi dữ liệu sau thời điểm backup sẽ mất.

### 7.4. Khôi phục file đính kèm (khi mất `media/`)

```bash
tar -tzf backup/media_YYYY-MM-DD_HHMMSS.tgz | head
tar -xzf backup/media_YYYY-MM-DD_HHMMSS.tgz -C /srv/ticketdesk
sudo chown -R 1000:1000 /srv/ticketdesk/media
```
- Bước `chown` là bắt buộc: `tar` chạy bằng user `deploy` nên file giải nén thuộc `1001:1002`, trong khi
  container chạy bằng user `app` (uid `1000`) và cần ghi được vào `media/` khi người dùng tải file lên.
- Muốn xem trước mà không đụng file thật: giải nén vào thư mục tạm rồi `diff -rq <tạm>/media/attachments media/attachments`.

### 7.5. Nhật ký diễn tập

| Ngày | Kịch bản | Kết quả | Thời gian |
|---|---|---|---|
| 2026-12-16 | backup → xóa vài ticket qua admin → `restore.sh` | Số ticket trở về như trước khi xóa; `/healthz/` ok | `restore.sh`: **5,5 s** (`real 0m5.514s`) + vài giây Gunicorn khởi động |
| 2026-12-21 | `restore.sh` bản mới (có chờ `/healthz/`) từ bản backup vừa tạo khi deploy | Số ticket **10005** → **10005**; script tự chờ đến khi `/healthz/` ok (2 lần thử lỗi lúc Gunicorn đang khởi động) | **27 s** (`real 0m26.998s`), đã gồm thời gian Gunicorn khởi động |
| 2026-12-22 | Redis chết (8.4): `$C stop redis` → quan sát → `$C start redis` | Xem chi tiết ở mục 8.4. Worker tự kết nối lại, **không cần restart**; mất 1 lượt auto-close của beat | Redis trả `PONG` sau **1 s**; worker kết nối lại sau khoảng **10 s** |
| 2026-12-22 | Khôi phục `media/` (7.4) vào thư mục tạm, so với `media/` đang chạy | **17/17** file đính kèm giống hệt (`diff -rq` không khác); file giải nén thuộc `1001:1002` nên bước `chown` là cần thiết | Giải nén **0,13 s** (bản backup 9 MB) |
| 2026-12-22 | Hết ổ đĩa (8.3): chạy các lệnh chẩn đoán; không làm đầy ổ thật (nguy hiểm cho database) | Ổ 19 GB, dùng 45%; `backup/` 102 MB, `media/` 9,6 MB, journal 56 MB; 8 image app, có thể thu hồi **1,08 GB**. Chốt chặn `MIN_FREE_MB` đã thử ở lần test script ngày 21/12 | Dưới 1 phút |
| 2026-12-22 | Redis chết, lần 2, sau khi deploy bản sửa (8.4): `docker stop` → đo → `docker start` | `/healthz/` **503**; đổi trạng thái không còn lỗi; KPI đọc DB; `.delay()` báo lỗi sau **0,8 s**. Worker tự kết nối lại | Redis tắt **12 s**; `/healthz/` về 200 sau **2 s**; worker kết nối lại sau **1 s** |

Số liệu đếm (`select count(*) from tickets`): **10005** → xóa 3 ticket → **10002** → khôi phục → **10005**.

---

## 8. Sự cố thường gặp

### 8.1. Site trả 502 Bad Gateway
1. `$C ps` — `web` có `Up` không? Không → `$C logs --tail=100 web` tìm nguyên nhân, `$C start web`.
2. Vừa deploy/restore → đợi 5–10 giây.
3. `web` chạy nhưng vẫn 502 → `curl -s http://127.0.0.1:8000/healthz/` trên VM; nếu ok thì xem Nginx:
   `sudo nginx -t && sudo systemctl status nginx`.

### 8.2. `/healthz/` trả 503 (mất database)
1. `$C ps db` → nếu dừng: `$C start db`.
2. Log lỗi `failed to resolve host 'db'` = container `db` không chạy (DNS nội bộ Docker chỉ có tên của container đang chạy).
3. `$C logs --tail=100 db` — xem có lỗi đĩa đầy, dữ liệu hỏng không. Hỏng dữ liệu → mục 7.3.

### 8.3. Hết ổ đĩa (đã diễn tập phần chẩn đoán, 2026-12-22)
```bash
df -h /                                   # dùng > 90% là nguy hiểm
docker system df                          # image/volume/cache chiếm bao nhiêu
du -sh /srv/ticketdesk/backup /srv/ticketdesk/media
docker image prune -a --filter "until=336h"   # xóa image không dùng > 14 ngày
sudo journalctl --vacuum-size=200M
```
- Giữ lại ít nhất 2–3 image `sha-` gần nhất để còn rollback.
- `backup.sh` kiểm tra chỗ trống trước khi ghi: còn dưới 1 GB (`MIN_FREE_MB`) thì dừng với
  `Error: only … MB free`, không ghi gì (để `pg_dump` không làm đầy ổ đang chứa database). Lỗi này xuất hiện
  ở cron 03:00 (`backup/backup.log`) và ở job `deploy` (deploy dừng trước `migrate`).
- Xử lý: giải phóng chỗ bằng các lệnh trên rồi chạy lại; chỉ dùng `SKIP_BACKUP=1` khi buộc phải deploy bản sửa ngay.
- **Không** dùng `docker volume prune` / `docker compose down -v`: xóa luôn dữ liệu PostgreSQL.

### 8.4. Redis chết (đã diễn tập, 2026-12-22)
```bash
$C ps redis
$C exec redis redis-cli ping              # mong đợi PONG
$C start redis                            # hoặc: $C restart redis
$C logs --tail=20 worker | grep -i "Connected to redis"   # worker tự kết nối lại
```
Kết quả diễn tập (Redis dừng khoảng 30 giây, code trước bản sửa bên dưới):

| Thành phần | Khi Redis chết | Sau khi bật lại |
|---|---|---|
| `/healthz/`, trang đăng nhập | Vẫn **200** (session nằm trong PostgreSQL) → **UptimeRobot không báo động** | 200 |
| Trang dùng cache (KPI dashboard) | `ConnectionError` → lỗi 500 | Bình thường |
| Đổi trạng thái ticket (nhận, giải quyết, đóng…) | Lưu vào DB **thành công**, nhưng xóa cache KPI sau commit lỗi → người dùng thấy 500 dù thao tác đã lưu | Bình thường |
| Gửi email (`.delay`) | Treo khoảng **25 s** rồi `RuntimeError`; email đó **mất**, không tự gửi lại | Bình thường |
| Worker | Log `Cannot connect to redis` mỗi vài giây | **Tự kết nối lại** sau khoảng 10 s, không cần restart |
| Beat | Lượt `auto-close` đúng lúc Redis chết bị bỏ (`SchedulingError`) | Lượt kế tiếp (16:15) gửi và chạy thành công |

- Chỉ restart `worker beat` nếu sau khoảng 1 phút vẫn không thấy `Connected to redis` trong log.
- Redis chỉ chứa hàng đợi và cache: mất dữ liệu Redis không mất ticket, nhưng task đang chờ có thể mất.

Bản sửa sau diễn tập (đã deploy ngày 2026-12-22, PR #34, image `sha-2f70de9`):

| Điểm yếu | Sửa | Hành vi mới khi Redis chết |
|---|---|---|
| UptimeRobot không thấy | `/healthz/` kiểm tra cả Redis | `/healthz/` trả **503** → UptimeRobot báo động; `deploy.sh` cũng dừng |
| Đổi trạng thái đã lưu nhưng báo 500 | Các việc sau commit chạy với `on_commit(..., robust=True)` | Thao tác thành công như bình thường; lỗi xóa cache / gửi email được ghi log và lên Sentry |
| Dashboard KPI lỗi 500 | Lỗi cache thì đọc thẳng DB | Trang hiển thị bình thường (chậm hơn một chút) |
| `.delay()` treo ~25 s | Task gửi email đặt `ignore_result=True` (không chờ result backend thử lại 20 lần) | Chỉ còn một lần thử kết nối rồi bỏ; email đó vẫn **mất** và có trong log |

- Đo ở Docker local (DNS chậm hơn VM): `.delay()` khi Redis chết từ **195 s** xuống **8 s**.

Diễn tập lại trên production sau khi deploy bản sửa (2026-12-22, 18:16:59 → 18:17:11, Redis tắt 12 s):

| Kiểm tra | Trước bản sửa | Sau bản sửa |
|---|---|---|
| `/healthz/` | 200 | **503** `{"status": "error"}`; về 200 sau **2 s** khi bật lại Redis |
| Việc sau commit (xóa cache KPI) | Ném lỗi → 500 | Không ném lỗi (0,1 s) |
| KPI dashboard | `ConnectionError` | Đọc DB, đủ 4 chỉ số (0,1 s) |
| `.delay()` | Treo **25 s** rồi `RuntimeError` | `OperationalError` sau **0,8 s** |
| Worker | Kết nối lại sau khoảng 10 s | Kết nối lại sau **1 s**; `celery inspect ping` báo 1 node online |

- Cách đo: script chạy trong `manage.py shell` của container `web` (truyền qua stdin, không để lại file trên VM),
  dùng một ticket id không tồn tại nên không tạo dữ liệu hay email thật.
- Email bị mất trong lúc Redis chết không tự gửi lại: xem Sentry/log `Error calling` để biết ticket nào cần báo tay.

### 8.5. Migration lỗi khi deploy (Trên lý thuyết, chưa xử lý thật)
- `deploy.sh` dừng ở bước `migrate` (`set -e`) **trước** khi khởi động lại service → bản cũ vẫn đang chạy.
- PostgreSQL chạy mỗi migration trong một transaction → migration lỗi không để lại nửa chừng.
- Migration chạy xong nhưng làm sai dữ liệu → khôi phục từ bản `deploy.sh` vừa tạo ngay trước `migrate`
  (file `ticketdesk_*.dump` mới nhất có giờ trùng lần deploy, mục 7.3).
- Xử lý: đọc lỗi trong log job `deploy`, sửa migration, merge bản sửa. Không sửa tay schema trên production.
- Xóa/đổi tên cột đang dùng → **hai lần deploy**: lần 1 bỏ mọi chỗ code dùng cột, lần 2 mới xóa cột.
- CI có bước `makemigrations --check --dry-run`: quên tạo migration sẽ bị chặn trước khi build image.

### 8.6. Email không gửi được
```bash
$C exec web python manage.py sendtestemail <email>
$C logs --tail=50 worker | grep -i -E "smtp|mail|error"
```
- `535 BadCredentials` → App Password sai/đã bị thu hồi (đổi mật khẩu Google hoặc tắt 2FA sẽ thu hồi).
  Tạo App Password mới trên **đúng** tài khoản `EMAIL_HOST_USER`, 16 ký tự, **không dấu cách**.
- Sửa `.env` xong phải: `$C up -d --force-recreate web worker beat` (đặt `IMAGE_TAG` trước!).
- Form quên mật khẩu luôn báo thành công (chống dò email); giới hạn 3 lần/giờ/email,
  key Redis DB 1: `ticketdesk:1:password-reset:<email>`.

### 8.7. Chứng chỉ HTTPS
```bash
sudo certbot renew --dry-run
systemctl list-timers | grep certbot
```

### 8.8. Job `deploy` trên GitHub Actions thất bại
| Lỗi | Nguyên nhân |
|---|---|
| `Permission denied (publickey)` / `invalid format` | `VM_SSH_KEY` dán thiếu hoặc nhầm khóa `.pub` |
| `connect ... timed out` | `VM_HOST` sai hoặc firewall chặn cổng 22 |
| `curl: (22) ... 502` | Sau khoảng 1 phút chờ `/healthz/` mà web vẫn chưa lên → lỗi khởi động, xem `$C logs web` trên VM |
| `==> Backing up before migrations` rồi lỗi | `backup.sh` lỗi, ví dụ `Error: only … MB free` (mục 8.3) → deploy dừng, bản cũ vẫn chạy |

---

## 9. Thay đổi cấu hình (`.env`)

```bash
nano /srv/ticketdesk/.env
$C up -d --force-recreate web worker beat
```
- Giá trị có dấu cách hoặc `<`, `>` → đặt trong dấu nháy kép: `DEFAULT_FROM_EMAIL="TicketDesk <a@b.c>"`.
- Kiểm tra mà không in secret: `$C exec web python -c "import os; print(bool(os.environ.get('SENTRY_DSN')))"`.

---

## 10. Nhật ký sự cố đã gặp (tuần triển khai 11)

| # | Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|---|
| 1 | Deploy lần đầu: `failed to resolve host 'db'` | `run --no-deps web migrate` chạy khi `db` chưa bật | `deploy.sh` bật `db redis` trước khi migrate |
| 2 | `PermissionError: '/app/staticfiles/img'` | Thư mục host thuộc root, container chạy user `app` (uid 1000) | `sudo chown -R 1000:1000 /srv/ticketdesk/static /srv/ticketdesk/media` |
| 3 | Cảnh báo "models have changes not yet reflected in a migration" | Đổi `Meta.ordering` list → tuple | Migration `0005`; CI thêm `makemigrations --check` |
| 4 | Gửi mail: `SMTPServerDisconnected` rồi `535 BadCredentials` | App Password có dấu cách, sai thông tin đăng nhập | Bỏ dấu cách, tạo App Password mới, `--force-recreate` |
| 5 | Tiêu đề mail tiếng Việt bị vỡ trong Gmail | Python 3.12 gập header sai khi có UUID dài | Tiêu đề chỉ dùng 8 ký tự đầu của UUID; test round-trip tiêu đề |
| 6 | `-bash: exec: web: not found` | Biến `$C` chưa khai báo trong phiên SSH mới | Mục 2 |
| 7 | Nguy cơ chạy nhầm `:latest` | Quên `IMAGE_TAG` khi dùng compose tay; `develop` từng ghi đè `:latest` | Mục 2; CI chỉ gắn `:latest` từ `main` |
| 8 | Sentry không có issue khi `/healthz/` trả 503 | sentry-sdk 3.x mặc định không gửi log lỗi | `LoggingIntegration(event_level=logging.ERROR)` |
| 9 | `backup.sh`: `.env: line 18: syntax error` | Script `source .env`; giá trị `Name <email>` là cú pháp bash sai | Script đọc biến bên trong container `db`, không `source .env` |
| 10 | `502` ngay sau restore | `curl` chạy khi Gunicorn chưa khởi động xong | Đợi / vòng lặp `until curl ...` |
| 11 | `sshd -T` báo `permitrootlogin without-password` | Mặc định của image Google Cloud: root vẫn đăng nhập được bằng khóa | `echo 'PermitRootLogin no' \| sudo tee /etc/ssh/sshd_config.d/00-no-root-login.conf` → `sudo sshd -t && sudo systemctl restart ssh`. Tên file bắt đầu bằng `00-` vì OpenSSH lấy giá trị **đọc trước**; giữ phiên SSH cũ cho đến khi phiên mới vào được |
