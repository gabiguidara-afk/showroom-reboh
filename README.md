# Showroom Grupo ReboH

Aplicativo web (salva na tela inicial do celular) para escolher itens no showroom da Hering, aprovar a grade de tamanhos por loja e liberar o pedido.

## Como funciona (fluxo)
1. **Antes do showroom** — o Claude recebe o PDF de lançamentos e roda `scripts/importar_pdf.py`. Os itens aparecem no app com foto, referência, cor, preço de custo e de venda.
2. **No showroom** — quem está lá marca ✓ nos itens aprovados (aba *1. Escolher*). Ao marcar, o app já calcula a grade sugerida por loja com base no histórico de vendas por tamanho.
3. **Grades** (aba *2. Grades*) — revisa a sugestão loja a loja, ajusta se quiser e aprova. Botão "Aprovar todas as sugestões" para quem confia no cálculo.
4. **Pedido** (aba *3. Pedido*) — resumo por loja (itens, peças, valor a custo), CSV para conferência e botão "Liberar pedido". O Claude lança no portal da Hering quando a plataforma abrir.

Várias pessoas podem usar ao mesmo tempo: o que uma marca aparece na hora para a outra.

## Estrutura
```
app/        página web (index.html, config.js, manifest, ícones)  → GitHub Pages
supabase/   schema.sql → rodar uma vez no SQL Editor do Supabase
scripts/    importar_pdf.py (PDF → itens) · carregar_historico.py (BI → histórico de tamanhos)
```

## Instalação (uma vez)
1. **Supabase**: criar projeto → SQL Editor → colar `supabase/schema.sql` → Run. Em *Storage*, criar bucket público chamado `showroom`.
2. Copiar *Settings > API > Project URL* e *anon key* para `app/config.js`. Trocar o PIN.
3. **GitHub**: criar repositório, subir a pasta `app/` na raiz (ou configurar Pages para a pasta `app`). *Settings > Pages > Deploy from branch*.
4. No celular: abrir o link do GitHub Pages → Compartilhar → *Adicionar à Tela de Início*.

## Como a grade é sugerida
Para cada item, o app busca no histórico a chave `CATEGORIA|LINHA` (ex.: `CAMISETA|FEMININO`). Para cada loja:
- **quantas peças** = participação da loja nas vendas dessa chave × 12 peças por loja "média" (ajustável em `QTD_PADRAO_POR_ITEM`);
- **quais tamanhos** = proporção vendida de cada tamanho na própria loja.
Lojas que não trabalham Kids (Diogo de Faria) não recebem itens Kids. Sem histórico da chave, usa a linha inteira; sem nada, distribui por igual.

## Ambiente de teste
Importar o PDF do showroom de 2026 com `--teste` (`--nome "Verão 27 (treino)"`). O app mostra "AMBIENTE DE TESTE" no topo. Quando o showroom real for importado, ele passa a aparecer no lugar.
