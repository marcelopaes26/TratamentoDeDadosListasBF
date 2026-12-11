import os
import re
import pandas as pd
from dotenv import load_dotenv

# Carrega as variáveis do .env
load_dotenv()
origem = os.getenv('ORIGEM')
destino = os.getenv('DESTINO')

# Força leitura de colunas como texto para evitar notação científica
colunas_texto = ['CNPJ','DDD', 'Fone 1', 'Fone 2', 'Fone 3', 'Fone 4', 'Fone 5', 'TELEFONE', 'FONES', 'Contrato']
df_original = pd.read_excel(origem, sheet_name=None, dtype={col: str for col in colunas_texto})

# Fazer uma cópia da aba Base para tratar
df_envio_marketing = df_original['Base'].copy()
# df_black = df_original['Black'].copy()
# df_judicial = df_original['Judicial'].copy()
# df_cpf = df_original['CPF'].copy()
# df_cnpj = df_original['CNPJ'].copy()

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

def selecionar_ddd(ddd1, ddd2):
    for ddd in [ddd1, ddd2]:
        ddd_str = ''.join(filter(str.isdigit, str(ddd))) if pd.notna(ddd) else ''
        if ddd_str and ddd_str != '0' and ddd_str != '00':
            return ddd_str.zfill(2)
    return ''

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

# Chama a função selecionar_telefone() no Data Frame
# df_cpf['FONES'] = df_cpf.apply(
#     lambda row: selecionar_telefone(row['ddd_cel1'], row['cel1'], row['cel2'], row['cel3'], row['cel4']),
#     axis=1
# )

# df_envio_marketing = df_envio_marketing[~df_envio_marketing['Produto'].isin(['BF CHEQUE']) &
#                                         ~df_envio_marketing['Produto'].isin(['BF CONVÊNIO']) &
#                                         ~df_envio_marketing['Quem Cobra'].isin(['Agentes'])]

# df_envio_marketing['DDD_SELECIONADO'] = df_envio_marketing.apply(
#     lambda row: selecionar_ddd(row['DDD_02'], row['DDD_03']), axis=1
# )

df_envio_marketing['FONES'] = df_envio_marketing.apply(
    lambda row: selecionar_telefone(row['DDD'], row['Fone 1'], row['Fone 2'], row['Fone 3'], row['Fone 4'], row['Fone 5']),
    axis=1
)

df_envio_marketing = df_envio_marketing[df_envio_marketing['FONES'].str.strip() != '']

# Renomear as colunas Regional, Unidade, Cód. Carteira e Vlr Carteira Ativa
df_envio_marketing = df_envio_marketing.rename(columns={
    'Regional': 'REGIONAL',
    'Unidade': 'UNIDADE',
    'Contrato': 'CONTRATO',
    'Cód. Carteira': 'CÓD. CARTEIRA',
    'Produto': 'PRODUTO',
    'Vlr Carteira Ativa': 'VLR CARTEIRA ATIVA'
}).copy()

# df_cnpj = df_cnpj.rename(columns={
#     'Regional': 'REGIONAL',
#     'Unidade': 'UNIDADE',
#     'Cód. Carteira': 'CÓD. CARTEIRA',
#     'Produto': 'PRODUTO',
#     'Contrato': 'CONTRATO',
#     'Tipo Cadastro': 'TIPO CADASTRO',
#     'Nome': 'NOME',
#     'Vlr Risco': 'VLR RISCO'
# }).copy()

# Aplicar a remoção de telefones que estão na Black
# df_envio_marketing = df_envio_marketing[~df_envio_marketing['FONES'].isin(df_black['TELEFONE'])]

# Selecionar uma amostra de 1000 registros
#df_envio_marketing = df_envio_marketing.sample(n=1000, random_state=42)

# Chama a função limpar_nome() no Data Frame
df_envio_marketing['NOME'] = df_envio_marketing['Nome'].apply(limpar_nome)

# # Colunas ordenadas
# df_cpf = df_cpf[['REGIONAL', 'UNIDADE', 'CÓD. CARTEIRA', 'PRODUTO', 'CONTRATO', 'TIPO CADASTRO', 'NOME', 'VLR RISCO', 'FONES']]
# df_envio_marketing = df_envio_marketing[['REGIONAL', 'UNIDADE', 'CÓD. CARTEIRA', 'PRODUTO', 'CONTRATO', 'TIPO CADASTRO', 'NOME', 'VLR RISCO', 'FONES']]

# Remover vazios da coluna FONES
# df_envio_marketing = df_envio_marketing[df_envio_marketing['FONES'].str.strip() != '']

# # # # Aplicar a remoção de telefones que estão na Black
# df_envio_marketing = df_envio_marketing[~df_envio_marketing['FONES'].isin(df_black['TELEFONE'])]

# # # # Chama a função limpar_nome() no Data Frame
# df_envio_marketing['CONTRATO'] = df_envio_marketing['CONTRATO'].apply(limpar_contrato)

# df_envio_marketing = df_envio_marketing[~df_envio_marketing['CONTRATO'].isin(df_judicial['CONTRATO'])]

# Agrupar por FONES (caso tenha cliente duplicado com o mesmo número de telefone)
# e somar o valor emprestado e carteira ativa
df_envio_marketing = df_envio_marketing.groupby('FONES', as_index=False).agg({
    'REGIONAL': 'first',
    'UNIDADE': 'first',
    'CÓD. CARTEIRA': 'first',
    'CONTRATO': 'first',
    'NOME': 'first',
    'PRODUTO': 'first',
    'VLR CARTEIRA ATIVA': 'sum'
})

df_envio_marketing = df_envio_marketing[['REGIONAL', 'UNIDADE', 'CÓD. CARTEIRA', 'CONTRATO', 'NOME', 'PRODUTO', 'VLR CARTEIRA ATIVA', 'FONES']]

# Adicionar a nova aba Envio MKT na planilha original
# df_original['CPF tratados'] = df_cpf
# df_original['CNPJ tratados'] = df_cnpj
df_original['Envio MKT'] = df_envio_marketing

print("Processando...")

# Salvar resultado com todas as abas na mesma planilha
with pd.ExcelWriter(destino, engine='openpyxl', mode='w') as writer:
    for aba, df in df_original.items():
       df.to_excel(writer, sheet_name=aba, index=False)

# df_original.to_excel(destino, index=False)

print(f'Planilha salva em: {destino}')