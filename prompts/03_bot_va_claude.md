# 3-ҚАДАМ. Ботни ўрнатиш ва Claude обунасини улаш

## 3.1. Код ва муҳит (`zenix` фойдаланувчиси номидан)
1. `su - zenix -c "git clone https://github.com/urunboevashahnoza-collab/zenix-avto-chatbot ~/zenix-avto-chatbot"`. Агар 1-қадамда `persona/zenix.md` ни root папкасида тўлдирган бўлсанг, тўлдирилган файлни шу ерга нусхала.
2. `uv` ни ўрнат: `su - zenix -c "curl -LsSf https://astral.sh/uv/install.sh | sh"`.
3. Кутубхоналарни ўрнат: `su - zenix -c "cd ~/zenix-avto-chatbot && ~/.local/bin/uv sync"`.
4. `.env` файлини тайёрла: `cp .env.example .env`, эгасини `zenix` қил ва `chmod 600 .env`. Умумий бўлимни (TZ_NAME ва иш вақти) 1-қадамдаги жавоблар бўйича ўзинг тўлдир.
5. Мета учун тасодифий текшириш калити: `META_VERIFY_TOKEN=` қаторига `openssl rand -hex 16` натижасини ўзинг ёз. Бу махфий калит эмас, уни эгага кейин айтиш мумкин.

## 3.2. Claude обунаси (мия)
1. `zenix` учун Claude Code ўрнат: `su - zenix -c "curl -fsSL https://claude.ai/install.sh | bash"`.
2. `.env` даги `CLAUDE_BIN=` қаторига Claude Code'нинг тўлиқ йўлини ёз (одатда `/home/zenix/.local/bin/claude`).
3. Кириш: эгага шундай де: «Терминалда ёзинг: `su - zenix`, кейин `claude`. Чиққан ҳаволани браузерда очиб, Claude аккаунтингизга киринг. Кириб бўлгач `/exit` ва `exit` деб ёзинг, кейин менга "бўлди" денг.»
4. Муҳим: `zenix` муҳитида `ANTHROPIC_API_KEY` бўлмасин, акс ҳолда пуллик API ишлатилади. Ботнинг ўзи ҳам уни ўчириб қўяди.
5. Текшир: `su - zenix -c 'cd /tmp && claude -p "Салом деб 1 сўз ёз" --output-format json --tools ""'`. Натижада `"is_error":false` бўлиши керак.
   - `--tools` ёки `--output-format` хато берса, `claude --help` ни ўқи ва `.env` даги `CLAUDE_FLAGS` ни мос қил (JSON чиқиш ва асбобларсиз режим керак).
   - Агар Agent SDK кредити ҳали олинмаганини айтса, эгага support.claude.com'даги «Agent SDK credit» мақоласини топиб ҳаволасини бер ва кредитни ёқиб келишини сўра.

## 3.3. Қуруқ ишга тушириш
`su - zenix -c "cd ~/zenix-avto-chatbot && timeout 15 ~/.local/bin/uv run python -m bot.main"` — хатосиз ишга тушишини кўр (каналлар ҳали «йўқ» бўлиши нормал).

systemd сервисини ҳали ЁҚМА. Фақат файлни қўй: `cp deploy/zenix-bot.service /etc/systemd/system/ && systemctl daemon-reload`.

Ҳолатни ёз: `{"qadam":"3","holat":"tayyor"}`.
