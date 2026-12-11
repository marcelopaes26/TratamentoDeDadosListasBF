import pandas as pd

# 1. Ler o de/para (mapa carteira → cidade)
df_map = pd.read_csv(
    "C:\Users\diego.pissetti\Documents\Marcelo\Python\ComparativoDiario\de_para\map_agencia_carteira.csv",
    sep=",",           # ajuste se for ; 
    encoding="utf-8"
)

# Padronizar nomes de colunas (boa prática)
df_map.columns = ["CIDADE", "COD_CARTEIRA"]

# 2. Ler sua base principal
df_base = pd.read_excel("C:\Users\diego.pissetti\Documents\Marcelo\Python\TratamentoDeDadosListasBF\destino\Mora que pode virar Risco 01-2026.xlsx")

# Garantir mesmo tipo (evita erro silencioso)
df_base["CÓD. CARTEIRA"] = df_base["CÓD. CARTEIRA"].astype(str)
df_map["COD_CARTEIRA"] = df_map["COD_CARTEIRA"].astype(str)

# 3. Merge para trazer a cidade
df_final = df_base.merge(
    df_map,
    how="left",
    left_on="CÓD. CARTEIRA",
    right_on="COD_CARTEIRA"
)

# 4. (Opcional) remover coluna duplicada
df_final.drop(columns=["COD_CARTEIRA"], inplace=True)

# 5. Salvar resultado
df_final.to_excel("base_mora_com_cidade.xlsx", index=False)