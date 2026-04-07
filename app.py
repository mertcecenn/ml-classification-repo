from flask import Flask, request, render_template, send_file, session, redirect
import pandas as pd
import os
import tempfile
import uuid
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import io
import base64
from sklearn.impute import KNNImputer
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.neural_network import MLPClassifier

app = Flask(__name__)
app.secret_key = 'supersecretkey'

@app.route('/', methods=['GET', 'POST'])
def upload_file():
    if request.method == 'POST':
        for key in ['preprocessed_path', 'cleaned_file_path']:
            if key in session:
                try:
                    os.remove(session[key])
                except:
                    pass
        session.clear()

        file = request.files.get('file')
        models = request.form.getlist('model')

        if not file:
            return render_template("upload.html", error="Dosya yüklenemedi.")

        temp_name = f"{uuid.uuid4().hex}.xlsx"
        temp_path = os.path.join(tempfile.gettempdir(), temp_name)
        file.save(temp_path)

        df = pd.read_excel(temp_path)
        df.replace(["???", "-", "–"], pd.NA, inplace=True)
        df_before = df.copy()
        df.drop_duplicates(inplace=True)

        summary_table = pd.DataFrame({
            "Sütun": df.isnull().sum().index,
            "Eksik Değer Sayısı": df.isnull().sum().values
        })

        raw_pkl_path = os.path.join(tempfile.gettempdir(), f"raw_{uuid.uuid4().hex}.pkl")
        df_before.to_pickle(raw_pkl_path)

        session['models'] = models
        session['excel_path'] = temp_path
        session['raw_df_path'] = raw_pkl_path
        session.modified = True

        return render_template("missing_summary.html",
                               table=summary_table.to_html(index=False, classes="table table-bordered text-center"))
    return render_template("upload.html")


@app.route('/preprocessing', methods=['POST'])
def preprocessing():
    path = session.get('raw_df_path')
    if not path or not os.path.exists(path):
        return " Ön işlenmiş veri bulunamadı."

    df = pd.read_pickle(path)
    strategy = request.form['impute_choice']
    total_missing_before = df.isna().sum().sum()
    removed_duplicates = df.duplicated().sum()
    df.drop_duplicates(inplace=True)
    cleaned_df_for_excel = None

    if strategy == 'dropna':
        for col in df.columns:
            if df[col].dtype == 'object':
                df[col] = df[col].fillna("Bilinmiyor")
            else:
                df[col] = df[col].fillna(0)

        session['strategy_message'] = (
            f"<ul>"
            f"<li>{removed_duplicates} kayıt tekrar olduğu için silindi.</li>"
            f"<li>{int(total_missing_before)} hücre sütun bazlı temizlendi.</li>"
            "<li>Kategorik veriler normalize edildi.</li>"
            "<li>Sayısal sütunlar dönüştürüldü.</li>"
            "<li> Excel dosyasına kullanıcı için transform işlemi uygulandı.</li>"
            "</ul>"
        )
        cleaned_df_for_excel = df.copy()

    else:
        label_encoders = {}
        kategorik_kolonlar = df.select_dtypes(include='object').columns.tolist()

        for col in kategorik_kolonlar:
            if df[col].isnull().sum() > 0:
                try:
                    df[col].fillna(df[col].mode().iloc[0], inplace=True)
                except:
                    df[col].fillna("Bilinmiyor", inplace=True)

        for col in kategorik_kolonlar:
            le = LabelEncoder()
            df[col] = le.fit_transform(df[col].astype(str))
            label_encoders[col] = le

        imputer = KNNImputer(n_neighbors=3)
        df_numeric = pd.DataFrame(imputer.fit_transform(df), columns=df.columns)
        df = df_numeric.copy()

        df_excel = df_numeric.copy()
        for col, le in label_encoders.items():
            try:
                df_excel[col] = le.inverse_transform(df_excel[col].round().astype(int))
            except:
                pass

        cleaned_df_for_excel = df_excel
        session['strategy_message'] = (
            f"<ul>"
            f"<li>{removed_duplicates} kayıt tekrar olduğu için silindi.</li>"
            f"<li>{int(total_missing_before)} hücre KNN ile dolduruldu.</li>"
            "<li>Kategorik veriler sayısala dönüştürülerek modele aktarıldı.</li>"
            "<li> Excel dosyasına kullanıcı için transform işlemi uygulandı.</li>"
            "</ul>"
        )

    preprocessed_path = os.path.join(tempfile.gettempdir(), f"preprocessed_{uuid.uuid4().hex}.pkl")
    df.to_pickle(preprocessed_path)
    session['preprocessed_path'] = preprocessed_path

    cleaned_excel_path = os.path.join(tempfile.gettempdir(), f"cleaned_{uuid.uuid4().hex}.xlsx")
    cleaned_df_for_excel.to_excel(cleaned_excel_path, index=False)
    session['cleaned_file_path'] = cleaned_excel_path

    session.modified = True
    return redirect('/select_columns')


@app.route('/select_columns')
def select_columns():
    path = session.get('preprocessed_path')
    if not path or not os.path.exists(path):
        return redirect('/')

    df = pd.read_pickle(path)
    columns = [col for col in df.columns if df[col].nunique() > 1 and df[col].notna().sum() > 0]
    return render_template("select_columns.html", columns=columns)


@app.route('/egit', methods=['POST'])
def egit():
    path = session.get('preprocessed_path')
    if not path or not os.path.exists(path):
        return "Ön işlenmiş veri bulunamadı."

    df = pd.read_pickle(path)
    model_list = session.get('models')
    features = request.form.getlist('features')
    target = request.form.get('target')
    return model_egit(df, features, target, model_list)


def model_egit(df, features, target, model_list):
    df = df.copy()
    datetime_cols = df.select_dtypes(include=['datetime64', 'datetime64[ns]']).columns.tolist()
    df = df.drop(columns=datetime_cols)
    features = [f for f in features if f not in datetime_cols]
    if target in datetime_cols:
        return "Hedef olarak tarih/saat sütunu seçilemez."

    X = pd.get_dummies(df[features])
    y = df[target].astype(str)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

    model_map = {
        "decision_tree": ("Decision Tree", DecisionTreeClassifier()),
        "logistic_regression": ("Logistic Regression", LogisticRegression(max_iter=1000)),
        "knn": ("KNN", KNeighborsClassifier()),
        "random_forest": ("Random Forest", RandomForestClassifier()),
        "naive_bayes": ("Naive Bayes", GaussianNB()),
        "mlp": ("MLP", MLPClassifier(max_iter=1000))
    }

    results = []

    for key in model_list:
        model_name, clf = model_map.get(key, ("Unknown", DecisionTreeClassifier()))
        clf.fit(X_train, y_train)
        y_test_pred = clf.predict(X_test)
        y_train_pred = clf.predict(X_train)

        test_report = pd.DataFrame(classification_report(y_test, y_test_pred, output_dict=True, zero_division=1)).transpose()
        train_report = pd.DataFrame(classification_report(y_train, y_train_pred, output_dict=True, zero_division=1)).transpose()

        test_report.rename(index={"accuracy": "Doğruluk (Genel)", "macro avg": "Makro Ortalama", "weighted avg": "Ağırlıklı Ortalama"}, inplace=True)
        train_report.rename(index={"accuracy": "Doğruluk (Genel)", "macro avg": "Makro Ortalama", "weighted avg": "Ağırlıklı Ortalama"}, inplace=True)
        test_report.rename(columns={"precision": "Doğruluk", "recall": "Duyarlılık", "f1-score": "F1 Skoru", "support": "Destek"}, inplace=True)
        train_report.rename(columns={"precision": "Doğruluk", "recall": "Duyarlılık", "f1-score": "F1 Skoru", "support": "Destek"}, inplace=True)

        test_html = test_report.to_html(classes="table table-bordered", float_format="%.2f")
        train_html = train_report.to_html(classes="table table-bordered", float_format="%.2f")

        cm = confusion_matrix(y_test, y_test_pred)
        fig, ax = plt.subplots()
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax)
        ax.set_title("Confusion Matrix")
        buffer = io.BytesIO()
        fig.savefig(buffer, format='png')
        buffer.seek(0)
        grafik = base64.b64encode(buffer.read()).decode('utf-8')
        plt.close(fig)

        test_acc = round(accuracy_score(y_test, y_test_pred) * 100, 2)
        train_acc = round(accuracy_score(y_train, y_train_pred) * 100, 2)

        yorum = "Modelin doğruluğu düşüktür."
        if test_acc >= 90:
            yorum = "Model mükemmele yakın tahmin yapmaktadır."
        elif test_acc >= 75:
            yorum = "Model iyi bir doğrulukla tahmin yapmaktadır."
        elif test_acc >= 60:
            yorum = "Modelin doğruluğu orta düzeydedir."

        results.append({
            "model_name": model_name,
            "table": test_html,
            "train_table": train_html,
            "grafik": grafik,
            "accuracy": test_acc,
            "train_accuracy": train_acc,
            "yorum": yorum
        })

    return render_template("result.html", results=results, on_isleme=session.get("strategy_message"))


@app.route('/indir')
def indir_dosya():
    path = session.get("cleaned_file_path")
    if path and os.path.exists(path):
        return send_file(path, as_attachment=True)
    return "İndirilecek dosya bulunamadı."


if __name__ == '__main__':
    app.run(debug=True)
