# 5-ҚАДАМ. Instagram Direct (расмий Instagram API)

Мақсад: zenix.tj га келган Direct хабарлар `https://<домен>/webhook/instagram` га келсин ва бот улардан жавоб берсин. Бепул.

Аввал developers.facebook.com'да «Instagram API with Instagram Login» ҳужжатларини WebFetch билан ўқи: хабар юбориш (Messaging), webhook'лар ва ҳозирги API версияси. Қуйидаги номлар ўзгарган бўлиши мумкин, ҳужжатдагиси устун.

## 5.1. Instagram иловасида рухсат (эга, телефонда)
«Instagram → Созламалар → Хабарлар ва сторисларга жавоблар → Хабарларни бошқариш → Уланган воситалар → "Хабарларга рухсат бериш" ни ёқинг.»

## 5.2. Meta иловаси (эга браузерда, сен йўл кўрсатасан)
Ҳар бир бандни алоҳида бер ва «бўлди» дейишини кут:
1. https://developers.facebook.com → Facebook билан кириш → «My Apps» → «Create App». Тур: Business. Номи: `ZENIX Bot`.
2. Иловага «Instagram» маҳсулотини қўшинг → «API setup with Instagram login».
3. «Generate access tokens» → zenix.tj аккаунтини қўшинг ва рухсат беринг.
4. Webhooks бўлими:
   - Callback URL: `https://<домен>/webhook/instagram`
   - Verify token: `.env` даги `META_VERIFY_TOKEN` қиймати (уни эгага сен айтасан).
   - «messages» майдонига обуна бўлинг.
   - Агар бор бўлса, «message_echoes» га ҳам обуна бўлинг. Шунда эга ўзи ёзганда бот жим туради.
5. Webhook текширувидан олдин ботни ишга тушир: `systemctl start zenix-bot`. Текширувдан кейин яна `stop`.
6. Эгага де: «Токенни ва Instagram App Secret'ни `nano /home/zenix/zenix-avto-chatbot/.env` орқали `IG_ACCESS_TOKEN=` ва `IG_APP_SECRET=` қаторларига қўйинг.» Токен узоқ муддатли бўлсин (long-lived). Бот уни ҳар 7 кунда ўзи янгилайди.
7. `.env` даги `GRAPH_VERSION` ни ҳужжатдаги жорий версияга мосла.

## 5.3. Live режим
Мижозларнинг хабарлари келиши учун илова **Live** режимда бўлиши керак:
- Privacy Policy URL: `https://<домен>/privacy` (бот бу саҳифани ўзи кўрсатади).
- Ҳужжатдан текшир: фақат ўз аккаунтинг билан ишлайдиган илова учун App Review керакми (Standard Access). Керак бўлса, эгага нима сўралишини оддий тилда тушунтир ва бу қадамни «xato/кутилмоқда» деб белгила.

## 5.4. Текширув
Ботни вақтинча ишга тушир. Эгадан бошқа аккаунтдан zenix.tj га «тест» деб ёзишини сўра. Логда хабар келганини (`journalctl -u zenix-bot -f`) ва жавоб кетганини кўр. Кейин `stop`.

Ҳолатни ёз: `{"qadam":"5","holat":"tayyor"}`.
