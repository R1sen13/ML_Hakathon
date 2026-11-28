from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "shared"
OUT_DIR = Path(__file__).resolve().parent / "eda_charts"
OUT_DIR.mkdir(exist_ok=True)

# =========================================================
# ЧАСТЬ 1. ЭКОНОМИКА И ОКУПАЕМОСТЬ (profit_table.csv)
# =========================================================
effects = pd.read_csv(DATA_DIR / "effects_overall.csv", sep=";")

# Прибыль на 1 клиента в месяц = m_c * прирост - (ставка / 100) * оборот_с_акцией
effects["profit_per_client_month"] = (
    effects["m_c"] * effects["uplift_rub"]
    - (effects["rate_pct"] / 100.0) * effects["mean_spend"]
)
# Стоимость для бюджета на 1 клиента за 3 месяца = (ставка / 100) * 3 * s0
effects["budget_cost_3m"] = (effects["rate_pct"] / 100.0) * 3.0 * effects["mean_s0"]
# Прибыль на 1 рубль бюджета (эту метрику отдаем Егору в оптимизатор)
effects["profit_per_budget_rub"] = (
    effects["profit_per_client_month"] * 3.0 / effects["budget_cost_3m"].replace(0, float("nan"))
)

effects.to_csv(DATA_DIR / "profit_table.csv", sep=";", index=False)

print("=== ТОП-7 САМЫХ ПРИБЫЛЬНЫХ ПАР (категория x ставка) ===")
cols = ["name", "rate_pct", "n_obs", "uplift_rub", "profit_per_client_month", "profit_per_budget_rub"]
print(effects.sort_values("profit_per_client_month", ascending=False)[cols].head(7).round(2).to_string(index=False))

print("\n=== ТОП-5 САМЫХ УБЫТОЧНЫХ ПАР ===")
print(effects.sort_values("profit_per_client_month", ascending=True)[cols].head(5).round(2).to_string(index=False))

# График 6: Окупаемость по категориям (лучшая ставка в каждой категории)
best_per_cat = effects.sort_values("profit_per_client_month", ascending=False).drop_duplicates("category_id")
best_per_cat = best_per_cat.sort_values("profit_per_client_month", ascending=True)
colors = ["#d55e00" if x < 0 else "#2b5c8f" for x in best_per_cat["profit_per_client_month"]]

plt.figure(figsize=(9, 6))
plt.barh(best_per_cat["name"], best_per_cat["profit_per_client_month"], color=colors)
plt.axvline(0, color="black", linewidth=1)
plt.title("6. Макс. прибыль на клиента в месяц по категориям (синий = плюс, красный = убыток)")
plt.xlabel("Прибыль на 1 клиента в месяц, руб.")
plt.tight_layout()
plt.savefig(OUT_DIR / "6_profit_by_category.png", dpi=150)

# =========================================================
# ЧАСТЬ 2. ML-МОДЕЛЬ + СХЕМА ROC-AUC (с учетом сегментов Афины)
# =========================================================
agg = pd.read_csv(DATA_DIR / "agg.csv", sep=";")
base24 = pd.read_csv(DATA_DIR / "base2024.csv", sep=";")
offers = pd.read_csv(DATA_DIR / "offers_log.csv", sep=";")
users = pd.read_csv(DATA_DIR / "users.csv", sep=";")
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")

# Собираем датасет по всем выданным акциям 2025 года
ml_df = (
    offers
    .merge(agg[["user_id", "month", "category_id", "spend"]], on=["user_id", "month", "category_id"], how="left")
    .merge(base24[["user_id", "category_id", "s0"]], on=["user_id", "category_id"], how="left")
    .merge(cats[["category_id", "m_c"]], on="category_id", how="left")
    .merge(users[["user_id", "age_at_window_end", "income_rub_year", "total_debt_rub",
                  "num_cards", "children_under18", "has_car", "credit_score", "segment"]],
           on="user_id", how="left")
)

# Если Афина уже сохранила segments.csv — автоматически подключаем её кластеры!
seg_path = DATA_DIR / "segments.csv"
if seg_path.exists():
    segs = pd.read_csv(seg_path, sep=";")
    ml_df = ml_df.merge(segs[["user_id", "segment_id"]], on="user_id", how="left")
    print("\n[OK] Сегменты Афины (segments.csv) успешно подключены к модели!")
else:
    print("\n[INFO] segments.csv пока не найден — обучаем на базовых признаках + банковском segment.")

ml_df["spend"] = ml_df["spend"].fillna(0.0)
ml_df["s0"] = ml_df["s0"].fillna(0.0)

# Целевая переменная: 1 — клиент потратил больше своей нормы 2024 года, 0 — нет
ml_df["target_uplift"] = (ml_df["spend"] > ml_df["s0"]).astype(int)

# Кодируем текстовый сегмент банка в числа и заполняем пропуски
ml_df = pd.get_dummies(ml_df, columns=["segment"], drop_first=True)
feature_cols = [
    "rate_pct", "s0", "m_c", "age_at_window_end", "income_rub_year",
    "total_debt_rub", "num_cards", "children_under18", "has_car", "credit_score"
] + [c for c in ml_df.columns if c.startswith("segment_")]

X = ml_df[feature_cols].fillna(0)
y = ml_df["target_uplift"]

# Честное разбиение по времени: учим на январе–июне 2025, проверяем на июле–сентябре 2025
train_mask = ml_df["month"] <= "2025-06"
test_mask = ml_df["month"] >= "2025-07"

X_train, y_train = X[train_mask], y[train_mask]
X_test, y_test = X[test_mask], y[test_mask]

# Сравниваем две модели (критерий жюри 1.3: сравнение методов)
logreg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
rf = RandomForestClassifier(n_estimators=150, max_depth=8, random_state=42)

logreg.fit(X_train, y_train)
rf.fit(X_train, y_train)

prob_lr = logreg.predict_proba(X_test)[:, 1]
prob_rf = rf.predict_proba(X_test)[:, 1]

auc_lr = roc_auc_score(y_test, prob_lr)
auc_rf = roc_auc_score(y_test, prob_rf)

print(f"\n=== СРАВНЕНИЕ ML-МОДЕЛЕЙ (тест: июль–сентябрь 2025) ===")
print(f"Logistic Regression ROC-AUC: {auc_lr:.4f}")
print(f"Random Forest       ROC-AUC: {auc_rf:.4f}")

# График 7: ROC-кривая
fpr_lr, tpr_lr, _ = roc_curve(y_test, prob_lr)
fpr_rf, tpr_rf, _ = roc_curve(y_test, prob_rf)

plt.figure(figsize=(6, 6))
plt.plot(fpr_lr, tpr_lr, label=f"Logistic Regression (AUC = {auc_lr:.3f})", color="#e69f00", linewidth=2)
plt.plot(fpr_rf, tpr_rf, label=f"Random Forest (AUC = {auc_rf:.3f})", color="#2b5c8f", linewidth=2)
plt.plot([0, 1], [0, 1], "k--", label="Случайная модель (AUC = 0.500)")
plt.title("7. ROC-кривая: прогноз роста трат от кэшбэка")
plt.xlabel("False Positive Rate (ложные срабатывания)")
plt.ylabel("True Positive Rate (верно угаданный рост)")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(OUT_DIR / "7_roc_auc_curve.png", dpi=150)

plt.show()