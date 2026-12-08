# 2-ҚАДАМ. Серверни тайёрлаш (root номидан)

Ҳамма буйруқни ўзинг бажар. Эгадан ҳеч нарса сўрама.

1. Тизимни янгила: `apt-get update && apt-get -y upgrade`. Кейин ўрнат: `git curl ufw fail2ban unattended-upgrades debian-keyring debian-archive-keyring apt-transport-https`.
2. Вақт: `timedatectl set-timezone Asia/Tashkent` (1-қадамда бошқа минтақа айтилган бўлса, ўшани қўй).
3. Фойдаланувчи: `adduser --disabled-password --gecos "" zenix`. Сервис шу фойдаланувчи номидан ишлайди. Унга sudo берма.
4. Firewall: `ufw allow OpenSSH && ufw allow 80,443/tcp && ufw --force enable`.
5. `systemctl enable --now fail2ban`. Хавфсизлик янгиланишлари автоматик ўрнатилишини ёқ (`dpkg-reconfigure -f noninteractive unattended-upgrades`).
6. SSH: эгадан сўра, у компьютеридан SSH калит билан кирадими. Агар фақат парол билан кирса, паролли киришни ЎЧИРМА. Эгага SSH калит ҳақида бир жумла айт ва кейинга қолдир.
7. HTTPS ва домен:
   - Серверни ташқи IP манзилини аниқла (`curl -4 -s ifconfig.me` ёки `hostname -I`).
   - Домен: IP'даги нуқталарни чизиқчага алмаштир ва охирига `.sslip.io` қўш. Масалан, `203.0.113.5` → `203-0-113-5.sslip.io`. Бу бепул хизмат.
   - Caddy'ни расмий репозиторийдан ўрнат (кўрсатмаси: caddyserver.com/docs/install, Debian/Ubuntu бўлими).
   - `deploy/Caddyfile` даги `DOMAIN` сўзини топилган домен билан алмаштир ва `/etc/caddy/Caddyfile` га ёз. Кейин `systemctl reload caddy`.
   - Текшир: `curl -sI https://<домен>/health`. Бот ҳали ишламаётгани учун 502 қайтиши нормал, муҳими сертификат хатосиз чиқсин.
8. Доменни эслаб қол. Бу манзил 5–6-қадамларда керак бўлади.

Ҳолатни ёз: `{"qadam":"2","holat":"tayyor","izoh":"<домен>"}`.
