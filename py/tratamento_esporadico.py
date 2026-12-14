import os
import re
import pandas as pd
from dotenv import load_dotenv

# Carrega as variáveis do .env
load_dotenv()
origem = os.getenv('ORIGEM')
destino = os.getenv('DESTINO')

# Força leitura de colunas como texto para evitar notação científica
colunas_texto = ['CPF - CNPJ', 'DDD', 'FONE 1', 'FONE 2', 'FONE 3', 'FONE 4', 'FONE 5', 'TELEFONE']
df_original = pd.read_excel(origem, sheet_name=None, dtype={col: str for col in colunas_texto})

# Fazer uma cópia da aba Base para tratar
df_envio_marketing = df_original['Base'].copy()

# Fazer uma cópia da aba Black para remover os telefones
df_black = df_original['Black'].copy()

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

# DDDs válidos no Brasil (evita enviar números com DDD 00, 39 etc.)
DDDS_VALIDOS = {
    '11', '12', '13', '14', '15', '16', '17', '18', '19', '21', '22', '24', '27', '28',
    '31', '32', '33', '34', '35', '37', '38', '41', '42', '43', '44', '45', '46', '47',
    '48', '49', '51', '53', '54', '55', '61', '62', '63', '64', '65', '66', '67', '68',
    '69', '71', '73', '74', '75', '77', '79', '81', '82', '83', '84', '85', '86', '87',
    '88', '89', '91', '92', '93', '94', '95', '96', '97', '98', '99'
}

def is_celular(numero):
    # Considera celular somente se tiver 11 dígitos, DDD válido e o 3º dígito for 9
    return numero and len(numero) == 11 and numero[:2] in DDDS_VALIDOS and numero[2] == '9'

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

# Remove números, pontos e espaços antes/depois do nome do cliente
# Usa [\W\d_] para não cortar letras acentuadas no fim do nome (ex.: JOSÉ)
def limpar_nome(nome):
  if (pd.isna(nome)):
    return ''
  # Remove tudo o que não for letra no início e final da string
  nome = re.sub(r'^[\W\d_]+|[\W\d_]+$', '', str(nome))
  # Remove espaços duplicados no meio do nome
  return re.sub(r'\s+', ' ', nome)

# Chama a função selecionar_telefone() no Data Frame
df_envio_marketing['FONES'] = df_envio_marketing.apply(
    lambda row: selecionar_telefone(row['DDD'], row['FONE 1'], row['FONE 2'], row['FONE 3'], row['FONE 4'], row['FONE 5']),
    axis=1
)

# Remover vazios da coluna FONES
df_envio_marketing = df_envio_marketing[df_envio_marketing['FONES'].str.strip() != '']

# Aplicar a remoção de telefones que estão na Black
df_envio_marketing = df_envio_marketing[~df_envio_marketing['FONES'].isin(df_black['TELEFONE'])]

# Chama a função limpar_nome() no Data Frame (trata a própria coluna NOME)
df_envio_marketing['NOME'] = df_envio_marketing['NOME'].apply(limpar_nome)

# Remover telefones duplicados, mantendo a primeira ocorrência
# (mantém todas as colunas originais da Base, sem agrupar valores)
df_envio_marketing = df_envio_marketing.drop_duplicates(subset='FONES', keep='first')

# Adicionar a nova aba Envio MKT na planilha original
df_original['Envio MKT'] = df_envio_marketing

print("Processando...")

# Salvar resultado com todas as abas na mesma planilha
with pd.ExcelWriter(destino, engine='openpyxl', mode='w') as writer:
    for aba, df in df_original.items():
       df.to_excel(writer, sheet_name=aba, index=False)

print(f'{len(df_envio_marketing)} registros na aba Envio MKT')
print(f'Planilha salva em: {destino}')
