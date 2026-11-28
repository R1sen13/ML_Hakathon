from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "shared"

# 1. Загружаем справочник категорий (нужен, чтобы знать, где eligible == 1)
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")
eligible_cats = set(cats.loc[cats["eligible"] == 1, "category_id"])

# 2. Читаем огромный transactions.csv кусками по 500 000 строк
parts = []
total_rows = 0
error_rows = 0
refund_rows = 0

usecols = ["user_id", "ts", "amount_rub", "category_id", "error"]
for chunk in pd.read_csv(DATA_DIR / "transactions.csv", sep=";", chunksize=500_000, usecols=usecols):
    total_rows += len(chunk)

    # Считаем ошибки (непрошедшие оплаты: нехватка средств, неверный ПИН и т.д.) и убираем их
    is_err = chunk["error"].notna()
    error_rows += is_err.sum()
    chunk = chunk[~is_err].copy()

    # Считаем возвраты (отрицательные суммы) и отделяем их от покупок
    refund_rows += (chunk["amount_rub"] < 0).sum()
    chunk["spend"] = chunk["amount_rub"].clip(lower=0)
    chunk["refund"] = (-chunk["amount_rub"]).clip(lower=0)
    chunk["month"] = chunk["ts"].str[:7]  # берем "ГГГГ-ММ"
    chunk["n_tx"] = 1

    grouped = chunk.groupby(["user_id", "month", "category_id"], as_index=False)[
        ["n_tx", "spend", "refund"]
    ].sum()
    parts.append(grouped)

# Склеиваем результаты со всех кусков
agg = pd.concat(parts, ignore_index=True).groupby(
    ["user_id", "month", "category_id"], as_index=False
)[["n_tx", "spend", "refund"]].sum()

print(f"Всего строк в transactions.csv: {total_rows:,}")
print(f"Удалено операций с ошибкой (error): {error_rows:,}")
print(f"Из оставшихся — возвратов (amount < 0): {refund_rows:,}")
print(f"Размер итоговой таблицы agg: {agg.shape}")

# 3. Считаем базу s0 за 2024 год (только положительные покупки, только eligible = 1)
agg_2024 = agg[agg["month"].str.startswith("2024-") & agg["category_id"].isin(eligible_cats)]
base2024 = (
    agg_2024.groupby(["user_id", "category_id"], as_index=False)["spend"]
    .sum()
    .rename(columns={"spend": "spend_2024_total"})
)
base2024["s0"] = base2024["spend_2024_total"] / 12.0  # среднемесячные траты за 12 месяцев 2024

total_s0 = base2024["s0"].sum()
budget_3m = 0.0025 * 3 * total_s0

print(f"\nСумма среднемесячных трат (s0) в eligible-категориях за 2024: {total_s0:,.2f} руб.")
print(f"Наш бюджет на 3 месяца (0,25% * 3 * сумма s0): {budget_3m:,.2f} руб.")
print("Есть ли в agg операции клиента 199?", (agg["user_id"] == 199).any())

# 4. Сохраняем результат (в parquet, если установлен pyarrow, иначе в csv)
try:
    agg.to_parquet(DATA_DIR / "agg.parquet", index=False)
    base2024.to_parquet(DATA_DIR / "base2024.parquet", index=False)
    print("Сохранено в agg.parquet и base2024.parquet")
except ImportError:
    agg.to_csv(DATA_DIR / "agg.csv", sep=";", index=False)
    base2024.to_csv(DATA_DIR / "base2024.csv", sep=";", index=False)
    print("pyarrow не установлен, поэтому сохранено в agg.csv и base2024.csv")