import os
import re
import csv
import pandas as pd
from dotenv import load_dotenv

# Carrega as variáveis do .env
load_dotenv()
origem = os.getenv('ORIGEM')
destino = os.getenv('DESTINO')

# O resultado é um .csv no layout de público das Redes Sociais (Meta),
# salvo com o mesmo nome do DESTINO, trocando a extensão para .csv
destino_csv = os.path.splitext(destino)[0] + '.csv'

# Força leitura de colunas como texto para evitar notação científica
colunas_texto = ['CPF_CNPJ', 'DDD', 'Fone 1', 'Fone 2', 'Fone 3', 'Fone 4', 'TELEFONE', 'Contrato', 'CONTRATO']
df_original = pd.read_excel(origem, sheet_name=None, dtype={col: str for col in colunas_texto})

# Fazer uma cópia da aba Base para tratar
df_tratados = df_original['Base'].copy()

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

def selecionar_telefone(ddd, f1, f2, f3, f4):
    ddd = ''.join(filter(str.isdigit, str(ddd))) if pd.notna(ddd) else ''
    fones = [f1, f2, f3, f4]

    # Tenta retornar celular válido
    for f in fones:
        f_limpo = limpar_fone(f, ddd)
        if is_celular(f_limpo):
            return f_limpo

    # Se não tiver celular, retorna em branco
    return ''

# Remove números, pontos e espaços antes/depois do nome do cliente
# (ex.: "13.077.828 BARBARA MELISSA PICININI" -> "BARBARA MELISSA PICININI")
# Usa [\W\d_] para não cortar letras acentuadas no fim do nome (ex.: JOSÉ)
def limpar_nome(nome):
  if (pd.isna(nome)):
    return ''
  nome = re.sub(r'^[\W\d_]+|[\W\d_]+$', '', str(nome))
  # Remove espaços duplicados no meio do nome
  return re.sub(r'\s+', ' ', nome)

# Separa o nome em primeiro nome (fn) e sobrenome (ln)
def separar_nome(nome):
    partes = nome.split(' ', 1)
    primeiro = partes[0].title()
    sobrenome = partes[1].title() if len(partes) > 1 else ''
    return pd.Series([primeiro, sobrenome])

# Retirar os produtos BF CONVENIO e EX CONVENIO
df_tratados = df_tratados[~df_tratados['Nome Produto'].isin(['BF CONVENIO']) &
                         ~df_tratados['Nome Produto'].isin(['EX CONVENIO'])]

# Chama a função selecionar_telefone() no Data Frame
df_tratados['FONES'] = df_tratados.apply(
    lambda row: selecionar_telefone(row['DDD'], row['Fone 1'], row['Fone 2'], row['Fone 3'], row['Fone 4']),
    axis=1
)

# Remover vazios da coluna FONES
df_tratados = df_tratados[df_tratados['FONES'].str.strip() != '']

# Aplicar a remoção de telefones que estão na Black
df_tratados = df_tratados[~df_tratados['FONES'].isin(df_black['TELEFONE'])]

# Chama a função limpar_nome() no Data Frame
df_tratados['NOME CLIENTE'] = df_tratados['Nome'].apply(limpar_nome)

# Agrupar por FONES (caso tenha cliente duplicado com o mesmo número de telefone)
df_tratados = df_tratados.groupby('FONES', as_index=False).agg({
    'NOME CLIENTE': 'first',
    'Cidade': 'first',
    'UF': 'first'
})

# Monta o layout do modelo "Lista Marketing - Redes Sociais.csv"
# O que não existe na planilha de origem fica em branco
colunas_modelo = ['email', 'email', 'email', 'phone', 'phone', 'phone', 'madid', 'fn', 'ln',
                  'zip', 'ct', 'st', 'country', 'dob', 'doby', 'gen', 'age', 'uid', 'value']

df_tratados[['FN', 'LN']] = df_tratados['NOME CLIENTE'].apply(separar_nome)

linhas = []
for _, row in df_tratados.iterrows():
    linhas.append([
        '', '', '',                                         # email, email, email
        f"55{row['FONES']}", '', '',                        # phone (com código do país 55), phone, phone
        '',                                                 # madid
        row['FN'], row['LN'],                               # fn, ln
        '',                                                 # zip
        '' if pd.isna(row['Cidade']) else row['Cidade'],    # ct
        '' if pd.isna(row['UF']) else row['UF'],            # st
        'BR',                                               # country
        '', '', '', '', '', ''                              # dob, doby, gen, age, uid, value
    ])

print("Processando...")

# Salvar o .csv separado por ponto e vírgula, igual ao modelo
# (escrito manualmente porque o modelo repete os nomes de colunas email/phone)
with open(destino_csv, 'w', newline='', encoding='utf-8') as arquivo:
    writer = csv.writer(arquivo, delimiter=';')
    writer.writerow(colunas_modelo)
    writer.writerows(linhas)

print(f'{len(linhas)} registros salvos em: {destino_csv}')
