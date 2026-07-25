"""Static trilingual glossary + PDF chrome strings for the customer report (plan 011).

Deliberately zero-LLM: definitions are written once, reviewed once, and can
never drift or be hallucinated. ``select_glossary`` renders only the terms
that actually appear in a given report's text, so the appendix stays short.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class GlossaryEntry(BaseModel):
    term_id: str
    # Lowercase substrings; if any appears in the report text, the entry renders.
    keywords: list[str] = Field(default_factory=list)
    # language -> (title, definition)
    translations: dict[str, tuple[str, str]] = Field(default_factory=dict)


GLOSSARY: list[GlossaryEntry] = [
    GlossaryEntry(
        term_id="ga",
        keywords=["genetic algorithm", " ga ", "ga cal", "calibration", "kalibrasyon", "kalibrierung"],
        translations={
            "en": ("GA — Genetic Algorithm", "An optimization method that evolves a population of candidate parameter sets over generations (selection, crossover, mutation) to find parameters whose simulated market best matches real price statistics."),
            "tr": ("GA — Genetik Algoritma", "Aday parametre kümelerinden oluşan bir popülasyonu nesiller boyunca evrimleştiren (seçilim, çaprazlama, mutasyon) ve simüle edilen piyasası gerçek fiyat istatistiklerine en çok benzeyen parametreleri bulan bir optimizasyon yöntemi."),
            "de": ("GA — Genetischer Algorithmus", "Ein Optimierungsverfahren, das eine Population von Parameterkandidaten über Generationen weiterentwickelt (Selektion, Crossover, Mutation), um Parameter zu finden, deren simulierter Markt den realen Preisstatistiken am besten entspricht."),
        },
    ),
    GlossaryEntry(
        term_id="acf",
        keywords=["acf", "autocorrelation", "otokorelasyon", "autokorrelation"],
        translations={
            "en": ("ACF — Autocorrelation Function", "Measures how strongly a series is correlated with its own past values at different lags. Near-zero autocorrelation of returns alongside positive autocorrelation of squared returns is a classic signature of real markets."),
            "tr": ("ACF — Otokorelasyon Fonksiyonu", "Bir serinin farklı gecikmelerdeki kendi geçmiş değerleriyle korelasyonunu ölçer. Getirilerde sıfıra yakın, karesi alınmış getirilerde pozitif otokorelasyon, gerçek piyasaların klasik bir imzasıdır."),
            "de": ("ACF — Autokorrelationsfunktion", "Misst, wie stark eine Zeitreihe mit ihren eigenen Vergangenheitswerten bei verschiedenen Verzögerungen korreliert. Nahezu null Autokorrelation der Renditen bei positiver Autokorrelation der quadrierten Renditen ist eine klassische Signatur realer Märkte."),
        },
    ),
    GlossaryEntry(
        term_id="fat_tails",
        keywords=["fat tail", "kurtosis", "kalın kuyruk", "basıklık", "fette ränder", "kurtosis"],
        translations={
            "en": ("Fat tails (excess kurtosis)", "Extreme daily moves occur far more often than a normal distribution predicts. A realistic market simulation must reproduce this before its risk statements can be taken seriously."),
            "tr": ("Kalın kuyruklar (aşırı basıklık)", "Aşırı günlük hareketler, normal dağılımın öngördüğünden çok daha sık gerçekleşir. Gerçekçi bir piyasa simülasyonu, risk ifadeleri ciddiye alınmadan önce bunu yeniden üretebilmelidir."),
            "de": ("Fette Ränder (Exzess-Kurtosis)", "Extreme Tagesbewegungen treten weit häufiger auf, als eine Normalverteilung vorhersagt. Eine realistische Marktsimulation muss dies reproduzieren, bevor ihre Risikoaussagen ernst genommen werden können."),
        },
    ),
    GlossaryEntry(
        term_id="vol_clustering",
        keywords=["volatility clustering", "oynaklık kümelenmesi", "volatilitätscluster"],
        translations={
            "en": ("Volatility clustering", "Calm days follow calm days and turbulent days follow turbulent days — volatility arrives in clusters rather than independently. One of the stylized facts the engine is validated against."),
            "tr": ("Oynaklık kümelenmesi", "Sakin günleri sakin günler, çalkantılı günleri çalkantılı günler izler — oynaklık bağımsız değil, kümeler halinde gelir. Motorun doğrulandığı stilize gerçeklerden biridir."),
            "de": ("Volatilitätsclusterung", "Auf ruhige Tage folgen ruhige, auf turbulente Tage turbulente — Volatilität tritt in Clustern auf, nicht unabhängig. Eine der stilisierten Fakten, gegen die die Engine validiert wird."),
        },
    ),
    GlossaryEntry(
        term_id="herding",
        keywords=["herding", "sürü", "herden"],
        translations={
            "en": ("Herding intensity / direction", "How strongly simulated participants cluster on the same side of the market (intensity, 0–1) and which side that is (direction, −1 to +1). Capital-weighted herding weights each participant by capital, exposing crowd-vs-whale splits."),
            "tr": ("Sürü davranışı yoğunluğu / yönü", "Simüle edilen katılımcıların piyasanın aynı tarafında ne kadar güçlü kümelendiği (yoğunluk, 0–1) ve bunun hangi taraf olduğu (yön, −1 ile +1 arası). Sermaye ağırlıklı sürü ölçümü, her katılımcıyı sermayesiyle ağırlıklandırarak kalabalık-balina ayrışmalarını ortaya çıkarır."),
            "de": ("Herdenverhalten — Intensität / Richtung", "Wie stark sich simulierte Teilnehmer auf derselben Marktseite ballen (Intensität, 0–1) und welche Seite das ist (Richtung, −1 bis +1). Kapitalgewichtetes Herdenverhalten gewichtet jeden Teilnehmer mit seinem Kapital und legt Divergenzen zwischen Masse und Großanlegern offen."),
        },
    ),
    GlossaryEntry(
        term_id="two_vols",
        keywords=["intraday range", "realized vol", "gün içi", "realisierte vol"],
        translations={
            "en": ("Intraday range vs realized volatility", "Two different volatility numbers appear in this report: the latest bar's intraday range ((high−low)/open) and the close-to-close standard deviation over a window (realized volatility). They answer different questions and are never interchangeable."),
            "tr": ("Gün içi aralık vs gerçekleşen oynaklık", "Bu raporda iki farklı oynaklık sayısı yer alır: son çubuğun gün içi aralığı ((yüksek−düşük)/açılış) ve bir pencere üzerindeki kapanıştan kapanışa standart sapma (gerçekleşen oynaklık). Farklı soruları yanıtlarlar ve asla birbirinin yerine kullanılamazlar."),
            "de": ("Intraday-Spanne vs realisierte Volatilität", "In diesem Bericht erscheinen zwei verschiedene Volatilitätszahlen: die Intraday-Spanne des letzten Balkens ((Hoch−Tief)/Eröffnung) und die Standardabweichung von Schluss zu Schluss über ein Fenster (realisierte Volatilität). Sie beantworten unterschiedliche Fragen und sind nie austauschbar."),
        },
    ),
    GlossaryEntry(
        term_id="walk_forward",
        keywords=["walk-forward", "holdout", "out-of-sample", "örneklem dışı"],
        translations={
            "en": ("Walk-forward holdout (out-of-sample)", "Calibrated parameters are judged on recent data that the calibration never saw. Beating the defaults in-sample is easy; the verdict only counts if it holds out-of-sample."),
            "tr": ("İleriye dönük doğrulama (örneklem dışı)", "Kalibre edilen parametreler, kalibrasyonun hiç görmediği yakın tarihli verilerle değerlendirilir. Örneklem içinde varsayılanları geçmek kolaydır; hüküm ancak örneklem dışında da geçerliyse sayılır."),
            "de": ("Walk-Forward-Holdout (Out-of-Sample)", "Kalibrierte Parameter werden an aktuellen Daten beurteilt, die die Kalibrierung nie gesehen hat. Die Defaults in-sample zu schlagen ist einfach; das Urteil zählt nur, wenn es out-of-sample Bestand hat."),
        },
    ),
    GlossaryEntry(
        term_id="agreement_fraction",
        keywords=["agreement", "replication", "replikasyon", "replikation"],
        translations={
            "en": ("Agreement fraction", "The numeric engine runs many independent seeded replications of the same day. The verdict's confidence is simply the share of replications agreeing on a direction — an honest frequency with an explicit denominator, not an invented probability."),
            "tr": ("Uzlaşma oranı", "Sayısal motor aynı günü birçok bağımsız, tohumlanmış replikasyonla çalıştırır. Hükmün güveni, bir yönde uzlaşan replikasyonların payıdır — uydurulmuş bir olasılık değil, paydası açıkça belirtilmiş dürüst bir frekans."),
            "de": ("Übereinstimmungsanteil", "Die numerische Engine führt viele unabhängige, geseedete Replikationen desselben Tages aus. Die Konfidenz des Urteils ist schlicht der Anteil der Replikationen, die in einer Richtung übereinstimmen — eine ehrliche Häufigkeit mit explizitem Nenner, keine erfundene Wahrscheinlichkeit."),
        },
    ),
    GlossaryEntry(
        term_id="baselines",
        keywords=["baseline", "always-up", "persistence", "xgboost"],
        translations={
            "en": ("Baselines (XGBoost / always-UP / persistence)", "Every hit rate in this report is shown next to three reference strategies scored on the identical day set: the platform's ML model, always predicting UP, and repeating yesterday's direction. A hit rate without baselines and its denominator is meaningless."),
            "tr": ("Kıyas çizgileri (XGBoost / hep-YUKARI / süreklilik)", "Bu rapordaki her isabet oranı, aynı gün kümesi üzerinde puanlanan üç referans stratejiyle birlikte gösterilir: platformun ML modeli, hep YUKARI tahmini ve dünün yönünü tekrarlama. Kıyas çizgileri ve paydası olmayan bir isabet oranı anlamsızdır."),
            "de": ("Baselines (XGBoost / immer-AUFWÄRTS / Persistenz)", "Jede Trefferquote in diesem Bericht steht neben drei Referenzstrategien, die auf identischer Tagesmenge bewertet werden: das ML-Modell der Plattform, stets AUFWÄRTS vorhersagen und die gestrige Richtung wiederholen. Eine Trefferquote ohne Baselines und Nenner ist bedeutungslos."),
        },
    ),
    GlossaryEntry(
        term_id="trap",
        keywords=["trap", "tuzak", "falle", "bull trap", "bear trap"],
        translations={
            "en": ("Bull / bear trap", "A price move that lures one side of the market in before reversing against it. The game-theory layer estimates a trap type and probability from the strategic position of the simulated participant groups."),
            "tr": ("Boğa / ayı tuzağı", "Piyasanın bir tarafını içeri çektikten sonra aleyhine dönen fiyat hareketi. Oyun teorisi katmanı, simüle edilen katılımcı gruplarının stratejik konumundan bir tuzak türü ve olasılığı tahmin eder."),
            "de": ("Bullen- / Bärenfalle", "Eine Preisbewegung, die eine Marktseite anlockt, bevor sie sich gegen sie wendet. Die Spieltheorie-Ebene schätzt Fallentyp und -wahrscheinlichkeit aus der strategischen Position der simulierten Teilnehmergruppen."),
        },
    ),
    GlossaryEntry(
        term_id="liquidity_hunt",
        keywords=["liquidity", "likidite", "liquidität", "stop-loss"],
        translations={
            "en": ("Liquidity-hunt zone", "A price area where stop-loss orders are likely clustered, making it attractive for large players to push price there to fill their own orders. Here it is a simulated incentive estimate, not observed order-book data."),
            "tr": ("Likidite avı bölgesi", "Zarar-durdur emirlerinin muhtemelen kümelendiği, büyük oyuncuların kendi emirlerini doldurmak için fiyatı oraya itmesini cazip kılan fiyat bölgesi. Buradaki değer, gözlemlenen emir defteri verisi değil, simüle edilmiş bir teşvik tahminidir."),
            "de": ("Liquiditätsjagd-Zone", "Ein Preisbereich, in dem sich Stop-Loss-Orders wahrscheinlich ballen, was es für große Akteure attraktiv macht, den Preis dorthin zu drücken. Hier ist es eine simulierte Anreizschätzung, keine beobachteten Orderbuchdaten."),
        },
    ),
    GlossaryEntry(
        term_id="crowded_side",
        keywords=["crowded", "kalabalık", "überfüllt"],
        translations={
            "en": ("Crowded side", "The side of the market (long or short) where the simulation places the majority of positioning — historically the side most exposed when the market turns."),
            "tr": ("Kalabalık taraf", "Simülasyonun pozisyonlanmanın çoğunluğunu yerleştirdiği piyasa tarafı (uzun veya kısa) — tarihsel olarak piyasa döndüğünde en çok maruz kalan taraf."),
            "de": ("Überfüllte Seite", "Die Marktseite (Long oder Short), auf der die Simulation die Mehrheit der Positionierung verortet — historisch die Seite, die bei einer Marktwende am stärksten exponiert ist."),
        },
    ),
    GlossaryEntry(
        term_id="rsi",
        keywords=["rsi"],
        translations={
            "en": ("RSI — Relative Strength Index", "A 0–100 momentum oscillator (Wilder). Readings above ~70 are conventionally called overbought, below ~30 oversold; they describe momentum, not a guaranteed reversal."),
            "tr": ("RSI — Göreceli Güç Endeksi", "0–100 arası bir momentum osilatörü (Wilder). ~70 üzeri değerler geleneksel olarak aşırı alım, ~30 altı aşırı satım olarak adlandırılır; momentum tanımlarlar, garanti bir dönüş değil."),
            "de": ("RSI — Relative-Stärke-Index", "Ein Momentum-Oszillator von 0–100 (Wilder). Werte über ~70 gelten konventionell als überkauft, unter ~30 als überverkauft; sie beschreiben Momentum, keine garantierte Umkehr."),
        },
    ),
]


def select_glossary(texts: list[str], language: str) -> list[tuple[str, str]]:
    """Entries whose keywords appear in any of the report's texts, in list order."""
    haystack = " ".join(t.lower() for t in texts if t)
    selected: list[tuple[str, str]] = []
    for entry in GLOSSARY:
        if any(k in haystack for k in entry.keywords):
            title, definition = entry.translations.get(language) or entry.translations["en"]
            selected.append((title, definition))
    return selected


# ── PDF chrome — static per-language strings, $0 and drift-free ──────────────

CHROME: dict[str, dict[str, str]] = {
    "en": {
        "report_title": "Daily Behavioral Market Report",
        "subtitle": "Simulation-based research · KZAI Finance",
        "sec_executive": "Executive Summary",
        "sec_market": "Market Overview",
        "sec_simulation": "Behavioral Simulation",
        "sec_market_maker": "Market-Maker Incentive Model (simulated)",
        "sec_game_theory": "Game-Theory Evaluation (simulated)",
        "sec_scenarios": "Scenarios",
        "sec_engine": "Numeric Population Engine",
        "sec_calibration": "GA Calibration Status",
        "sec_track": "Track Record",
        "sec_observations": "Observations",
        "sec_recommendations": "What to Monitor",
        "sec_risk": "Risk & Limitations",
        "sec_glossary": "Glossary",
        "verdict_llm": "LLM simulation",
        "verdict_engine": "Numeric engine",
        "verdict_ml": "ML model",
        "not_available": "Not available for this date.",
        "small_sample": "Sample below the 30-evaluated-day credibility threshold — treat hit rates as provisional.",
        "fallback_note": "Narrative auto-generated from stored figures (LLM writer unavailable).",
        "disclaimer": "Simulated research output. For informational purposes only. Not financial advice.",
        "generated_from": "Generated from stored runs",
        "col_metric": "Metric",
        "col_value": "Value",
        "track_hit": "Hit rate",
        "track_directional": "Directional hit rate",
        "track_days": "Evaluated days",
        "track_baseline_xgb": "Baseline — XGBoost",
        "track_baseline_up": "Baseline — always UP",
        "track_baseline_persistence": "Baseline — persistence",
        "track_excluded": "Runs excluded / superseded / no realized price",
    },
    "tr": {
        "report_title": "Günlük Davranışsal Piyasa Raporu",
        "subtitle": "Simülasyon tabanlı araştırma · KZAI Finance",
        "sec_executive": "Yönetici Özeti",
        "sec_market": "Piyasa Görünümü",
        "sec_simulation": "Davranışsal Simülasyon",
        "sec_market_maker": "Piyasa Yapıcı Teşvik Modeli (simüle)",
        "sec_game_theory": "Oyun Teorisi Değerlendirmesi (simüle)",
        "sec_scenarios": "Senaryolar",
        "sec_engine": "Sayısal Popülasyon Motoru",
        "sec_calibration": "GA Kalibrasyon Durumu",
        "sec_track": "Performans Kaydı",
        "sec_observations": "Gözlemler",
        "sec_recommendations": "İzlenmesi Gerekenler",
        "sec_risk": "Risk ve Sınırlamalar",
        "sec_glossary": "Sözlük",
        "verdict_llm": "LLM simülasyonu",
        "verdict_engine": "Sayısal motor",
        "verdict_ml": "ML modeli",
        "not_available": "Bu tarih için mevcut değil.",
        "small_sample": "Örneklem, 30 değerlendirilmiş gün güvenilirlik eşiğinin altında — isabet oranlarını geçici kabul edin.",
        "fallback_note": "Anlatı, kayıtlı rakamlardan otomatik üretildi (LLM yazarı kullanılamadı).",
        "disclaimer": "Simüle edilmiş araştırma çıktısıdır. Yalnızca bilgilendirme amaçlıdır. Yatırım tavsiyesi değildir.",
        "generated_from": "Kayıtlı çalıştırmalardan üretildi",
        "col_metric": "Metrik",
        "col_value": "Değer",
        "track_hit": "İsabet oranı",
        "track_directional": "Yönlü isabet oranı",
        "track_days": "Değerlendirilen gün",
        "track_baseline_xgb": "Kıyas — XGBoost",
        "track_baseline_up": "Kıyas — hep YUKARI",
        "track_baseline_persistence": "Kıyas — süreklilik",
        "track_excluded": "Hariç tutulan / yenisiyle değişen / gerçekleşen fiyatı olmayan",
    },
    "de": {
        "report_title": "Täglicher Verhaltensbasierter Marktbericht",
        "subtitle": "Simulationsbasierte Research · KZAI Finance",
        "sec_executive": "Zusammenfassung",
        "sec_market": "Marktüberblick",
        "sec_simulation": "Verhaltenssimulation",
        "sec_market_maker": "Market-Maker-Anreizmodell (simuliert)",
        "sec_game_theory": "Spieltheoretische Bewertung (simuliert)",
        "sec_scenarios": "Szenarien",
        "sec_engine": "Numerische Populations-Engine",
        "sec_calibration": "GA-Kalibrierungsstatus",
        "sec_track": "Erfolgsbilanz",
        "sec_observations": "Beobachtungen",
        "sec_recommendations": "Zu beobachten",
        "sec_risk": "Risiken & Grenzen",
        "sec_glossary": "Glossar",
        "verdict_llm": "LLM-Simulation",
        "verdict_engine": "Numerische Engine",
        "verdict_ml": "ML-Modell",
        "not_available": "Für dieses Datum nicht verfügbar.",
        "small_sample": "Stichprobe unter der Glaubwürdigkeitsschwelle von 30 bewerteten Tagen — Trefferquoten als vorläufig betrachten.",
        "fallback_note": "Text automatisch aus gespeicherten Zahlen erzeugt (LLM-Autor nicht verfügbar).",
        "disclaimer": "Simulierte Research-Ausgabe. Nur zu Informationszwecken. Keine Finanzberatung.",
        "generated_from": "Erzeugt aus gespeicherten Läufen",
        "col_metric": "Kennzahl",
        "col_value": "Wert",
        "track_hit": "Trefferquote",
        "track_directional": "Richtungs-Trefferquote",
        "track_days": "Bewertete Tage",
        "track_baseline_xgb": "Baseline — XGBoost",
        "track_baseline_up": "Baseline — immer AUFWÄRTS",
        "track_baseline_persistence": "Baseline — Persistenz",
        "track_excluded": "Ausgeschlossen / ersetzt / ohne realisierten Preis",
    },
}


def chrome(language: str) -> dict[str, str]:
    """Chrome strings for a language, falling back to English."""
    return CHROME.get(language, CHROME["en"])
