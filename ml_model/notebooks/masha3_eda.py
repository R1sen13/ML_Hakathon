from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "shared"
OUT_DIR = Path(__file__).resolve().parent / "eda_charts"
OUT_DIR.mkdir(exist_ok=True)

# 1. Загружаем готовый agg.csv, пользователей и категории
agg = pd.read_csv(DATA_DIR / "agg.csv", sep=";")
users = pd.read_csv(DATA_DIR / "users.csv", sep=";")
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")

# Берем только 2024 год
agg24 = agg[agg["month"].str.startswith("2024-")].merge(
    cats[["category_id", "name", "eligible"]], on="category_id", how="left"
)

# --- Статистика для консоли ---
client_month = agg24.groupby(["user_id", "month"], as_index=False)["spend"].sum()
print("1) Месячные траты клиента в 2024:")
print(f"   Среднее: {client_month['spend'].mean():,.0f} руб. | Медиана: {client_month['spend'].median():,.0f} руб. | Макс: {client_month['spend'].max():,.0f} руб.")

total_spend = agg24["spend"].sum()
total_refund = agg24["refund"].sum()
print(f"\n2) Доля возвратов (refund / spend) в 2024: {total_refund / total_spend * 100:.2f}%")

cat_stats = agg24.groupby("name", as_index=False)[["n_tx", "spend", "refund"]].sum()
cat_stats["refund_pct"] = cat_stats["refund"] / cat_stats["spend"].replace(0, 1) * 100
print("\nТоп-5 категорий по обороту (spend):")
print(cat_stats.sort_values("spend", ascending=False)[["name", "spend", "n_tx", "refund_pct"]].head(5).to_string(index=False))

print("\nТоп-5 категорий по числу покупок (n_tx):")
print(cat_stats.sort_values("n_tx", ascending=False)[["name", "n_tx", "spend"]].head(5).to_string(index=False))

monthly = agg24.groupby("month", as_index=False)["spend"].sum()
print("\n3) Оборот по месяцам 2024:")
print(monthly.to_string(index=False))

user24 = agg24.groupby("user_id", as_index=False)["spend"].sum().merge(
    users[["user_id", "segment", "income_rub_year"]], on="user_id", how="left"
)
print("\n4) Годовые траты 2024 по сегментам банка:")
print(user24.groupby("segment")["spend"].agg(["count", "mean", "median"]).round(0))

# --- График 1: Гистограмма месячных трат клиента ---
plt.figure(figsize=(8, 4))
plt.hist(client_month["spend"].clip(upper=client_month["spend"].quantile(0.99)), bins=40, color="#2b5c8f", edgecolor="white")
plt.title("1. Распределение месячных трат клиента (2024, без топ-1% выбросов)")
plt.xlabel("Траты за месяц, руб.")
plt.ylabel("Число клиент-месяцев")
plt.tight_layout()
plt.savefig(OUT_DIR / "1_hist_monthly_spend.png", dpi=150)

# --- График 2: Оборот и число покупок по категориям (топ-10) ---
top10 = cat_stats.sort_values("spend", ascending=True).tail(10)
fig, axes = plt.subplots(1, 2, figsize=(12, 5))
axes[0].barh(top10["name"], top10["spend"] / 1e6, color="#2b5c8f")
axes[0].set_title("Топ-10 категорий по обороту (млн руб.)")
axes[1].barh(top10["name"], top10["n_tx"] / 1e3, color="#e69f00")
axes[1].set_title("Число покупок в этих категориях (тыс. шт.)")
plt.tight_layout()
plt.savefig(OUT_DIR / "2_categories_spend_vs_count.png", dpi=150)

# --- График 3: Boxplot трат по топ-8 категориям ---
top8_names = cat_stats.sort_values("spend", ascending=False).head(8)["name"].tolist()
box_data = [agg24.loc[agg24["name"] == n, "spend"].clip(upper=50000) for n in top8_names]
plt.figure(figsize=(10, 5))
plt.boxplot(box_data, tick_labels=top8_names, showfliers=False)
plt.xticks(rotation=25, ha="right")
plt.title("3. Разброс месячных трат в топ-8 категориях (2024)")
plt.ylabel("Траты в месяц, руб.")
plt.tight_layout()
plt.savefig(OUT_DIR / "3_boxplot_categories.png", dpi=150)

# --- График 4: Сезонность по месяцам 2024 ---
plt.figure(figsize=(9, 4))
plt.plot(monthly["month"], monthly["spend"] / 1e6, marker="o", color="#2b5c8f", linewidth=2)
plt.xticks(rotation=45)
plt.title("4. Динамика общих трат по месяцам (2024)")
plt.ylabel("Оборот, млн руб.")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(OUT_DIR / "4_seasonality_2024.png", dpi=150)

# --- График 5: Траты vs Доход и Сегмент банка ---
plt.figure(figsize=(8, 5))
for seg, color in [("mass", "#56b4e9"), ("affluent", "#e69f00"), ("premium", "#d55e00")]:
    sub = user24[user24["segment"] == seg]
    plt.scatter(sub["income_rub_year"] / 1e6, sub["spend"] / 1e6, alpha=0.5, label=seg, color=color)
plt.title("5. Годовые траты (2024) vs Годовой доход по сегментам")
plt.xlabel("Годовой доход, млн руб.")
plt.ylabel("Годовые траты 2024, млн руб.")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(OUT_DIR / "5_income_vs_spend_segment.png", dpi=150)

plt.show()
print(f"\nВсе 5 графиков сохранены в папку: {OUT_DIR}")