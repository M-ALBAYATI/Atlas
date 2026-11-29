# Atlas tarayıcı konteyneri: kılavuz görselleri için test kullanıcısıyla UAT'ı açan Playwright MCP.
# Taban imaj: Node 22, Chromium (/ms-playwright), /app/cli.js (@playwright/mcp) ve /app/node_modules/playwright taşıyan bir imaj.
# Sunucu internete çıkmadığı için taban, sunucuda zaten bulunan bir imajdan etiketlenir (server/SETUP.md "Tarayıcı konteyneri").
ARG TABAN=atlas-tarayici-taban:1
FROM ${TABAN}
USER root
# tabanda Atlas'ın kullanmadığı her şey çıkar (başka uygulamanın kodu, Claude Code)
RUN rm -rf /app/merkez /usr/local/bin/claude && mkdir -p /atlas /cikti
# tara.mjs + ortak.mjs: kılavuz taraması (Claude'suz; `codemap_server.py guide` işi tara_<rol> konteynerinde çalıştırır)
COPY giris.mjs engel.cjs kayit.cjs kimlik.cjs cdn.cjs baslat.mjs pdf.mjs ortak.mjs tara.mjs /atlas/
RUN chmod -R a+rX /atlas
WORKDIR /atlas
USER node
CMD ["node", "/atlas/baslat.mjs"]
