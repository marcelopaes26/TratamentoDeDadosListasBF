import os
import re
import pandas as pd
from dotenv import load_dotenv

# Carrega as variáveis do .env
load_dotenv()
origem = os.getenv('ORIGEM')
destino = os.getenv('DESTINO')

# Força leitura de colunas como texto para evitar notação científica
colunas_texto = ['CPF/CNPJ', 'DDD', 'Fone 01', 'Fone 02', 'Fone 03', 'TELEFONE', 'Contrato', 'CONTRATO']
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

def selecionar_telefone(ddd, f1, f2, f3):
    ddd = ''.join(filter(str.isdigit, str(ddd))) if pd.notna(ddd) else ''
    fones = [f1, f2, f3]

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

# Retirar os contratos de Convênio e óbito (Carteira Sede)
# df_tratados = df_tratados[~df_tratados['Produto'].isin(['BF CONVÊNIO']) &
#                           ~df_tratados['Produto'].isin(['BF CHEQUE']) &
#                           ~df_tratados['Regional'].isin(['IMB']) &
#                           ~df_tratados['Regional'].isin(['FQN']) &
#                           ~df_tratados['Regional'].isin(['XXR']) &
#                           ~df_tratados['Nome Agente'].isin(['BF-SEDE - TESTE TI']) &
#                           ~df_tratados['Tipo Cadastro'].isin(['Cliente'])]

# Chama a função limpar_contrato() no Data Frame
# df_tratados['CONTRATO'] = df_tratados['Contrato'].apply(limpar_contrato)

# Aplicar a remoção de contratos que estão na Judicial
df_tratados = df_tratados[~df_tratados['Contrato'].isin(df_judicial['CONTRATO'])]

# Chama a função selecionar_telefone() no Data Frame
df_tratados['FONES'] = df_tratados.apply(
    lambda row: selecionar_telefone(row['DDD'], row['Fone 01'], row['Fone 02'], row['Fone 03']),
    axis=1
)

# Remover vazios da coluna FONES
df_tratados = df_tratados[df_tratados['FONES'].str.strip() != '']

# Renomear as colunas Regional, Unidade, Cód. Carteira e Vlr Risco
df_tratados = df_tratados.rename(columns={
    'Contrato': 'CONTRATO',
    'Vlr Risco': 'VLR RISCO',
    'Prestação': 'PRESTAÇÃO',
    'Dias em Atraso': 'ATRASO DIAS',
    'Obs': 'OBS'
}).copy()

# Aplicar a remoção de telefones que estão na Black
df_tratados = df_tratados[~df_tratados['FONES'].isin(df_black['TELEFONE'])]

# Chama a função limpar_nome() no Data Frame
df_tratados['NOME'] = df_tratados['Nome Cliente'].apply(limpar_nome)

# Agrupar por FONES (caso tenha cliente duplicado com o mesmo número de telefone)
# e somar o valor emprestado
df_tratados = df_tratados.groupby('FONES', as_index=False).agg({
    'CONTRATO': 'first',
    'NOME': 'first',
    'VLR RISCO': 'sum',
    'PRESTAÇÃO': 'sum',
    'ATRASO DIAS': 'first',
    'OBS': 'first'
})

# Soma da mora por telefone
# df_risco = (
#     df_tratados
#         .groupby('FONES', as_index=False)['VLR RISCO']
#         .sum()
# )

# # Mantém 1 linha por telefone (primeira ocorrência)
# df_base = (
#     df_tratados
#         .drop_duplicates(subset='FONES', keep='first')
#         .drop(columns='VLR RISCO')
# )

# # Junta tudo
# df_tratados = df_base.merge(df_risco, on='FONES', how='left')

# Colunas ordenadas
df_tratados = df_tratados[['CONTRATO', 'NOME', 'VLR RISCO', 'PRESTAÇÃO', 'ATRASO DIAS', 'FONES', 'OBS']]

# Adicionar a nova aba Envio MKT na planilha original
df_original['Envio MKT'] = df_tratados

print("Processando...")

# Salvar resultado com todas as abas na mesma planilha
with pd.ExcelWriter(destino, engine='openpyxl', mode='w') as writer:
    for aba, df in df_original.items():
       df.to_excel(writer, sheet_name=aba, index=False)

print(f'Planilha salva em: {destino}')
