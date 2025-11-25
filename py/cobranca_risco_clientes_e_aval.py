import os
import re
import pandas as pd
from dotenv import load_dotenv

# Carrega as variáveis do .env
load_dotenv()
origem = os.getenv('ORIGEM')
destino = os.getenv('DESTINO')

# Força leitura de colunas como texto para evitar notação científica
colunas_texto = ['CPF/CNPJ', 'DDD', 'Fone 1', 'Fone 2', 'Fone 3', 'Fone 4', 'Fone 5', 'TELEFONE', 'Contrato', 'CONTRATO']
df_original = pd.read_excel(origem, sheet_name=None, dtype={col: str for col in colunas_texto})

# Fazer uma cópia da aba Base para tratar
df_tratados = df_original['Base'].copy()

# Fazer uma cópia da aba Black para remover os telefones
df_black = df_original['Black'].copy()

# Fazer uma cópia da aba Judicial para remover os contratos
df_judicial = df_original['Judicial'].copy()

def limpar_ddd(ddd):
    if pd.isna(ddd):
        return ''
    return re.sub(r'/D','', ddd).zfill(2)

def limpar_fone(fone, ddd):
    if pd.isna(fone):
        return ''
    fone = ''.join(filter(str.isdigit, str(fone)))

    if len(fone) == 9:
        # Celular sem DDD
        return f'{ddd}{fone}'

    elif len(fone) == 8:
        # Pode ser fixo ou celular antigo sem o 9º dígito
        # Se não começa com 2, 3, 4 ou 5, é provavelmente celular antigo - adiciona o 9
        if fone[0] not in '2345':
            return f'{ddd}9{fone}' # celular antigo, adiciona o 9

    elif len(fone) == 11:
        # Já tem DDD, retorna como está
        # Caso o DDD iniciar com 0 e não ter o dígito 9, será feita a seguinte validação:
        if (fone.startswith('0')):
            return f'{fone[1:]}9{fone[2:]}'
        return f'{fone}'

    elif len(fone) == 10:
        # Número com DDD mas sem 9º dígito
        if fone[2] not in '2345':
          return f'{fone[:2]}9{fone[2:]}'

    elif len(fone) == 12:
        # Número com DDD iniciando em zero e com o 9º dígito
        if fone.startswith('0'):
          return f'{fone[1:]}'

    return '' # ignora fixo com DDD

def is_celular(numero):
    # Considera celular somente se tiver 11 dígitos e o 3º for 9
    return numero and len(numero) == 11 and numero[2] == '9'

def selecionar_telefone(ddd, f1, f2, f3, f4, f5):
    ddd = ''.join(filter(str.isdigit, str(ddd))) if pd.notna(ddd) else ''
    fones = [f1, f2, f3, f4, f5]

    # Tenta retornar celular válido
    for f in fones:
        f_limpo = limpar_fone(f, ddd)
        if is_celular(f_limpo):
            return f_limpo

    # Se não tiver celular, retorna em branco
    return ''

# Remove números, pontos e espaços antes do nome do cliente
def limpar_nome(nome):
  if (pd.isna(nome)):
    return ''
  # Remove tudo o que não for letra no início e final da string
  return re.sub(r'^[^a-zA-Z]+|[^a-zA-Z]+$', '', nome)

# Remove o dígito após o número do contato
def limpar_contrato(contrato):
    if (pd.isna(contrato)):
        return ''
    return f'{contrato[:-2]}'

# Retirar os contratos de Convênio, Óbito (Carteira Sede) e Avalistas
df_tratados = df_tratados[~df_tratados['Produto'].isin(['BF CONVÊNIO']) &
                          ~df_tratados['Produto'].isin(['BF CHEQUE']) &
                          ~df_tratados['Regional'].isin(['MTZ'])]

# Chama a função limpar_contrato() no Data Frame
df_tratados['CONTRATO'] = df_tratados['Contrato'].apply(limpar_contrato)

# Aplicar a remoção de contratos que estão na Judicial
df_tratados = df_tratados[~df_tratados['CONTRATO'].isin(df_judicial['CONTRATO'])]

# Chama a função selecionar_telefone() no Data Frame
df_tratados['FONES'] = df_tratados.apply(
    lambda row: selecionar_telefone(row['DDD'], row['Fone 1'], row['Fone 2'], row['Fone 3'], row['Fone 4'], row['Fone 5']),
    axis=1
)

# Remover vazios da coluna FONES
df_tratados = df_tratados[df_tratados['FONES'].str.strip() != '']

# Renomear as colunas Regional, Unidade, Cód. Carteira e Vlr Carteira Ativa
df_tratados = df_tratados.rename(columns={
    'Regional': 'REGIONAL',
    'Unidade': 'UNIDADE',
    'Cód. Carteira': 'CÓD. CARTEIRA',
    'CPF/CNPJ': 'CPF - CNPJ',
    'Vlr Risco': 'VLR RISCO',
    'Produto': 'PRODUTO',
    'Tipo Cadastro': 'TIPO CADASTRO'
}).copy()

# Aplicar a remoção de telefones que estão na Black
df_tratados = df_tratados[~df_tratados['FONES'].isin(df_black['TELEFONE'])]

# Chama a função limpar_nome() no Data Frame
df_tratados['NOME'] = df_tratados['Nome'].apply(limpar_nome)

# Agrupar por FONES (caso tenha cliente duplicado com o mesmo número de telefone)
# e somar o valor emprestado
df_tratados = df_tratados.groupby('FONES', as_index=False).agg({
    'REGIONAL': 'first',
    'UNIDADE': 'first',
    'CÓD. CARTEIRA': 'first',
    'CONTRATO': 'first',
    'CPF - CNPJ': 'first',
    'VLR RISCO': 'first',
    'NOME': 'first',
    'PRODUTO': 'first',
    'TIPO CADASTRO': 'first'
})

# Segurança: normaliza o texto do tipo de cadastro
df_tratados['TIPO CADASTRO'] = df_tratados['TIPO CADASTRO'].astype(str).str.strip().str.lower()

# Separa clientes e avalistas
clientes = df_tratados[df_tratados['TIPO CADASTRO'] == 'cliente'].copy()
avalistas = df_tratados[df_tratados['TIPO CADASTRO'] == 'avalista'].copy()

# Se houver múltiplos avalistas no mesmo contrato, prioriza quem tem telefone válido;
# se empatar, mantém o primeiro na ordem por contrato
avalistas['_tem_fone'] = (avalistas['FONES'].astype(str).str.len() >= 10).astype(int)
avalistas = (
    avalistas
    .sort_values(['CONTRATO', '_tem_fone'], ascending=[True, False])
    #.drop_duplicates(subset=['CONTRATO'], keep='first')
    .drop(columns=['_tem_fone'])
)

# Merge left: garante 1 linha por cliente com, no máximo, 1 avalista
df_merged = clientes.merge(
    avalistas.add_suffix('_AVALISTA'),
    left_on='CONTRATO',
    right_on='CONTRATO_AVALISTA',
    how='left',
    suffixes=('_CLIENTE', '')  # já sufixamos manualmente nos avalistas
)

# renomear campos do cliente
df_merged = df_merged.rename(columns={
    'REGIONAL': 'REGIONAL',
    'UNIDADE': 'UNIDADE',
    'CÓD. CARTEIRA': 'CÓD. CARTEIRA',
    'PRODUTO': 'PRODUTO',
    'CPF - CNPJ': 'CPF - CNPJ_CLIENTE',
    'NOME': 'NOME_CLIENTE',
    'FONES': 'FONE_CLIENTE',
    'VLR RISCO': 'VLR_RISCO'          # usamos o VLR MORA do CLIENTE como referência única
})

# renomear campos do avalista (já estavam com _AVALISTA no merge)
df_merged = df_merged.rename(columns={
    'CPF - CNPJ_AVALISTA': 'CPF - CNPJ_AVALISTA',
    'NOME_AVALISTA': 'NOME_AVALISTA',
    'FONES_AVALISTA': 'FONE_AVALISTA',
    # se quiser manter o valor do avalista também, poderia chamar de 'VLR_MORA_AVALISTA'
})

# selecionar e ordenar as colunas exatamente como você pediu
df_final = df_merged[[
    'REGIONAL',
    'UNIDADE',
    'CÓD. CARTEIRA',
    'PRODUTO',
    'CONTRATO',
    'CPF - CNPJ_CLIENTE',
    'NOME_CLIENTE',
    'FONE_CLIENTE',
    'CPF - CNPJ_AVALISTA',
    'NOME_AVALISTA',
    'FONE_AVALISTA',
    'VLR_RISCO'
]].copy()

# ordenar por contrato (numérico quando possível)
df_final['_CONTRATO_NUM'] = pd.to_numeric(df_final['CONTRATO'], errors='coerce')
df_final = df_final.sort_values(['_CONTRATO_NUM', 'CONTRATO']).drop(columns=['_CONTRATO_NUM'])

# Deixar dados do cliente apenas na primeira linha de cada contrato
cols_cliente = [
    'REGIONAL',
    'UNIDADE',
    'CÓD. CARTEIRA',
    'PRODUTO',
    'CPF - CNPJ_CLIENTE',
    'NOME_CLIENTE',
    'FONE_CLIENTE',
    'VLR_RISCO'   # se quiser o valor só uma vez também
]

# True para as linhas que são repetidas do mesmo contrato (a partir da 2ª)
mask_dup = df_final.duplicated(subset=['CONTRATO'], keep='first')

# Zera (deixa em branco) os campos do cliente nas linhas repetidas
df_final.loc[mask_dup, cols_cliente] = ''

# gravar na aba
df_original['Envio MKT'] = df_final

print("Processando...")

# Salvar resultado com todas as abas na mesma planilha
with pd.ExcelWriter(destino, engine='openpyxl', mode='w') as writer:
    for aba, df in df_original.items():
       df.to_excel(writer, sheet_name=aba, index=False)

print(f'Planilha salva em: {destino}')
