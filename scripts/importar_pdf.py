#!/usr/bin/env python3
"""
Importa o PDF de lançamentos do showroom Hering para o Supabase.

Uso:
  python3 importar_pdf.py --pdf "Showroom Verao 27.pdf" --nome "Verão 27" [--teste] \
      --url $SUPABASE_URL --key $SUPABASE_SERVICE_KEY [--dry-run]

O que faz:
  1. Extrai o texto de cada página e procura blocos "referência + descrição + preço".
  2. Extrai a maior imagem de cada página e envia para o bucket "showroom" (foto do item).
  3. Cria o showroom e os itens. Com --dry-run só gera itens.json para conferência.

Os padrões de leitura (regex abaixo) são ajustados ao layout real do PDF da Hering
na primeira importação; depois disso rodam sozinhos a cada estação.
"""
import argparse, json, re, sys, os, subprocess, tempfile
import pdfplumber

# ---- padrões de leitura (ajustar ao PDF real) ---------------------------------
RE_REF    = re.compile(r'\b(\d{4}[A-Z0-9]{2,6})\b')            # ex.: 49FP, 4HFPXXX, 0201N0A
RE_PRECO  = re.compile(r'R\$\s?(\d{1,3}(?:\.\d{3})*,\d{2})')
RE_COR    = re.compile(r'\b(?:cor|COR)\s*[:\-]?\s*([A-Za-zÀ-ú0-9 ]{3,30})')
LINHAS    = {'FEMININO':'Feminino','MASCULINO':'Masculino','KIDS':'Kids','INFANTIL':'Kids','MENINA':'Kids','MENINO':'Kids','BÁSICO':'Básico','BASICO':'Básico'}
CATEGORIAS= ['CAMISETA','CAMISA','POLO','REGATA','BLUSA','CALÇA','CALCA','BERMUDA','SHORT','SAIA','VESTIDO','JAQUETA','MOLETOM','CASACO','MACACÃO','CROPPED','BODY','LEGGING','CUECA','MEIA','PIJAMA']

def grupo_grade(categoria, linha):
    if linha == 'Kids': return 'KIDS'
    if categoria in ('CALÇA','CALCA','BERMUDA','SAIA','SHORT') and linha != 'Kids': return 'ADULTO_NUM'
    return 'ADULTO_LETRA'

def brl(s): return float(s.replace('.','').replace(',','.'))

def ler_pdf(caminho):
    itens, ordem = [], 0
    with pdfplumber.open(caminho) as pdf:
        for n, pag in enumerate(pdf.pages, 1):
            txt = pag.extract_text() or ''
            up = txt.upper()
            linha = next((v for k,v in LINHAS.items() if k in up), None)
            categoria = next((c for c in CATEGORIAS if c in up), None)
            precos = [brl(p) for p in RE_PRECO.findall(txt)]
            refs = [r for r in RE_REF.findall(txt) if not r.isdigit()]
            cor = (RE_COR.search(txt) or [None, None])[1]
            # heurística: um item por referência encontrada na página
            for ref in dict.fromkeys(refs):
                ordem += 1
                desc = next((l.strip() for l in txt.split('\n') if ref in l and len(l.strip()) > len(ref)+3), f'{categoria or "Item"} {ref}')
                itens.append({
                    'referencia': ref, 'descricao': desc[:120], 'cor_nome': (cor or '').strip() or None,
                    'linha': linha, 'categoria': categoria.title() if categoria else None,
                    'grupo_grade': grupo_grade(categoria, linha),
                    'preco_custo': min(precos) if len(precos) >= 2 else None,
                    'preco_venda': max(precos) if precos else None,
                    'pagina_pdf': n, 'ordem': ordem,
                })
    return itens

def extrair_imagens(caminho, destino):
    """Uma imagem por página (render da página), para servir de foto do item."""
    os.makedirs(destino, exist_ok=True)
    subprocess.run(['pdftoppm','-png','-r','60',caminho, os.path.join(destino,'pag')], check=True)
    return {int(re.search(r'pag-(\d+)\.png', f).group(1)): os.path.join(destino, f)
            for f in os.listdir(destino) if f.endswith('.png')}

def enviar(itens, imagens, args):
    from supabase import create_client   # pip install supabase
    sb = create_client(args.url, args.key)
    sr = sb.table('showrooms').insert({'nome': args.nome, 'teste': args.teste, 'status': 'em_andamento'}).execute().data[0]
    for it in itens:
        it['showroom_id'] = sr['id']
        img = imagens.get(it['pagina_pdf'])
        if img:
            path = f"{sr['id']}/pag-{it['pagina_pdf']}.png"
            with open(img,'rb') as f:
                sb.storage.from_('showroom').upload(path, f.read(), {'content-type':'image/png','upsert':'true'})
            it['imagem_url'] = sb.storage.from_('showroom').get_public_url(path)
    for i in range(0, len(itens), 200):
        sb.table('itens').upsert(itens[i:i+200], on_conflict='showroom_id,referencia,cor_codigo').execute()
    print(f"Showroom '{args.nome}' criado com {len(itens)} itens (id {sr['id']}).")

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf', required=True); ap.add_argument('--nome', required=True)
    ap.add_argument('--teste', action='store_true'); ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--url', default=os.getenv('SUPABASE_URL')); ap.add_argument('--key', default=os.getenv('SUPABASE_SERVICE_KEY'))
    a = ap.parse_args()
    itens = ler_pdf(a.pdf)
    json.dump(itens, open('itens.json','w'), ensure_ascii=False, indent=1)
    print(f'{len(itens)} itens lidos → itens.json')
    if a.dry_run: sys.exit(0)
    if not (a.url and a.key): sys.exit('Informe --url e --key do Supabase')
    imagens = extrair_imagens(a.pdf, tempfile.mkdtemp())
    enviar(itens, imagens, a)
