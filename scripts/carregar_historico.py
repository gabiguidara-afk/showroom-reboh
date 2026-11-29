#!/usr/bin/env python3
"""
Carrega o histórico de vendas por tamanho (base da sugestão de grade) no Supabase.

Entrada: um CSV/XLSX exportado do Power BI (Analítico) com, no mínimo, as colunas:
  Loja | Grupo/Categoria | Linha (Feminino/Masculino/Kids) | Tamanho | Qtd Vendida
Os nomes das colunas são mapeados abaixo (COLUNAS). Pedidos de showrooms anteriores
podem ser carregados no mesmo formato com --fonte pedido (coluna Qtd Comprada).

Uso:
  python3 carregar_historico.py --arquivo vendas_verao26.xlsx --periodo "Verão 26" --fonte BI
"""
import argparse, os, sys
import pandas as pd

COLUNAS = {   # nome no arquivo -> campo interno (ajustar ao export real)
    'Loja': 'loja', 'Grupo': 'categoria', 'Categoria': 'categoria', 'Linha': 'linha',
    'Segmento': 'linha', 'Tamanho': 'tamanho', 'Qtd Vendida': 'qtd_vendida', 'Quantidade': 'qtd_vendida',
    'Qtd Comprada': 'qtd_comprada',
}
LOJAS = {'HERING ABILIO SOARES':'AB','HERING ACLIMACAO':'AC','HERING DR DIOGO DE FARIA':'DI',
         'HERING IPIRANGA':'IP','HS RUA LUIS GOIS':'LG','HS RUA MOLIERE':'MO',
         'AB':'AB','AC':'AC','DI':'DI','IP':'IP','LG':'LG','MO':'MO'}

def normalizar(df):
    df = df.rename(columns={c: COLUNAS[c] for c in df.columns if c in COLUNAS})
    faltam = {'loja','categoria','linha','tamanho'} - set(df.columns)
    if faltam: sys.exit(f'Colunas não encontradas: {faltam}. Colunas do arquivo: {list(df.columns)}')
    df['loja_id'] = df['loja'].astype(str).str.strip().str.upper().map(LOJAS)
    df = df[df['loja_id'].notna()]
    df['chave'] = (df['categoria'].astype(str).str.strip() + '|' + df['linha'].astype(str).str.strip()).str.upper()
    df['tamanho'] = df['tamanho'].astype(str).str.strip().str.upper()
    for c in ('qtd_vendida','qtd_comprada'):
        df[c] = pd.to_numeric(df.get(c, 0), errors='coerce').fillna(0)
    return df.groupby(['loja_id','chave','tamanho'], as_index=False)[['qtd_vendida','qtd_comprada']].sum()

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--arquivo', required=True); ap.add_argument('--periodo', required=True)
    ap.add_argument('--fonte', default='BI', choices=['BI','pedido','planilha'])
    ap.add_argument('--url', default=os.getenv('SUPABASE_URL')); ap.add_argument('--key', default=os.getenv('SUPABASE_SERVICE_KEY'))
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    df = pd.read_excel(a.arquivo) if a.arquivo.lower().endswith(('.xlsx','.xls')) else pd.read_csv(a.arquivo, sep=None, engine='python')
    res = normalizar(df); res['periodo'] = a.periodo; res['fonte'] = a.fonte
    print(res.head(20).to_string()); print(f'{len(res)} linhas (loja × categoria|linha × tamanho)')
    if a.dry_run: sys.exit(0)
    from supabase import create_client
    sb = create_client(a.url, a.key)
    rows = res.to_dict('records')
    for i in range(0, len(rows), 500):
        sb.table('historico_tamanhos').upsert(rows[i:i+500], on_conflict='loja_id,chave,tamanho,periodo,fonte').execute()
    print('Histórico carregado.')
