"""The fixed words of the template and the number formats, in Turkish and English.

The agent writes the analysis in the reader's language; everything the code prints (labels,
captions, the method note, figures) comes from here.
"""
from __future__ import annotations

from datetime import date, datetime

MONTHS = {
    "tr": ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}
MONTHS_LONG = {
    "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}

TEXT: dict[str, dict[str, str]] = {
    "tr": {
        "language_name": "Türkçe", "tagline": "kalabalık raporu", "question": "SORU",
        "close": "kapanış", "h24": "24 saat", "d7": "7 gün", "rsi": "RSI",
        "changes_reading": "Bu okumayı değiştirir:",
        "bullish_verdict": "yükseliş kararı", "bearish_verdict": "düşüş kararı", "neutral_unmarked": "nötr günler işaretsiz",
        "replay": "tekrar oynatma", "live": "canlı",
        "crowd_heading": "Kalabalık ne dedi, ne yaptı", "kzai_data": "KZAI VERİSİ",
        "read_bearish": "günü düşüş okuyan", "read_bullish": "günü yükseliş okuyan", "sold": "satan", "bought": "alan",
        "net_flow_caption": "Günlük net akış, bin $. Çizginin altı: satış ağır basıyor.",
        "temperament_caption": "Mizaç bazında alım (sağ) ve satım (sol), bin $.",
        "buys": "alım", "sells": "satım", "thousand_usd": "bin $",
        "traces_heading": "{day} gününün izleri",
        "dumped_red": "kırmızıda satış", "chased_green": "yeşili kovalama", "followed_leader": "taklit",
        "stopped_out": "zarar-kes",
        "similar_heading": "Kayıtta benzer günler", "similar_condition": "Koşul: {condition}.",
        "similar_n": "{n} gün bu koşulu sağlıyor ({total} günlük kayıtta); {full} tanesinin sonraki {h} günü kayıtta.",
        "similar_none": "Kayıttaki {total} günde bu koşulu sağlayan başka gün yok.",
        "cond_max_change_7d_pct": "7 günde %{v} ya da daha sert düşüş", "cond_min_change_7d_pct": "7 günde en az %{v} değişim",
        "cond_max_rsi": "RSI {v} ya da altı", "cond_min_rsi": "RSI {v} ya da üstü",
        "cond_max_change_24h_pct": "24 saatte %{v} ya da daha sert düşüş",
        "cond_min_change_24h_pct": "24 saatte en az %{v} değişim",
        "context_heading": "Piyasa bağlamı", "kirke_research": "KIRKE'NİN ARAŞTIRMASI",
        "fear_greed": "Korku-Açgözlülük", "dxy": "Dolar endeksi", "us10y": "ABD 10 yıllık", "spx": "S&P 500",
        "news_heading": "Günü taşıyan üç haber", "falsifiers_heading": "Bu okumayı ne çürütür",
        "sources_heading": "Kaynaklar", "retrieved": "alınma saati UTC",
        "method_heading": "Bu rapor nasıl okunur",
        "method_note": ("KZAI, hayat hikâyesi ve cüzdanı olan {n} yapay kişinin her gün aynı haberleri okuyup ne "
                        "yaptığını kaydeden bir simülasyondur. Buradaki kişiler gerçek yatırımcı değildir; sayılar "
                        "piyasayı değil simülasyonu anlatır."),
        "disclaimer": "Simüle bir araştırmadır. Yatırım tavsiyesi değildir.",
        "source_record": "Kaynak: KZAI kaydı, {population}.", "source_boundary": "{day} öncesi tekrar oynatma, sonrası canlı.",
        "source_window": "Kaynak: KZAI kaydı, {days}.",
        "mail_subject": "Raporun hazır: {title}", "mail_cta": "Raporun tamamını aç",
        "mail_footer": "PDF ekte. Simüle bir araştırmadır, yatırım tavsiyesi değildir.",
        "mail_unsubscribe": "Abonelikten çık", "mail_chart_alt": "Fiyat ve kalabalığın günlük kararları",
        "no_data": "veri yok",
    },
    "en": {
        "language_name": "English", "tagline": "crowd report", "question": "QUESTION",
        "close": "close", "h24": "24 hours", "d7": "7 days", "rsi": "RSI",
        "changes_reading": "This reading changes if:",
        "bullish_verdict": "bullish verdict", "bearish_verdict": "bearish verdict", "neutral_unmarked": "neutral days unmarked",
        "replay": "replay", "live": "live",
        "crowd_heading": "What the crowd said and what it did", "kzai_data": "KZAI DATA",
        "read_bearish": "read the day bearish", "read_bullish": "read the day bullish", "sold": "sold", "bought": "bought",
        "net_flow_caption": "Daily net flow, thousand $. Below the line: selling outweighs buying.",
        "temperament_caption": "Buying (right) and selling (left) by temperament, thousand $.",
        "buys": "buys", "sells": "sells", "thousand_usd": "k $",
        "traces_heading": "Traces of {day}",
        "dumped_red": "sold the red candle", "chased_green": "chased the green", "followed_leader": "copied someone",
        "stopped_out": "stopped out",
        "similar_heading": "Similar days in the record", "similar_condition": "Condition: {condition}.",
        "similar_n": "{n} days meet it (in a record of {total} days); {full} of them have their next {h} days on record.",
        "similar_none": "No other day among the record's {total} days meets this condition.",
        "cond_max_change_7d_pct": "a 7-day fall of {v}% or worse", "cond_min_change_7d_pct": "a 7-day change of at least {v}%",
        "cond_max_rsi": "RSI at or below {v}", "cond_min_rsi": "RSI at or above {v}",
        "cond_max_change_24h_pct": "a 24-hour fall of {v}% or worse",
        "cond_min_change_24h_pct": "a 24-hour change of at least {v}%",
        "context_heading": "Market context", "kirke_research": "KIRKE'S RESEARCH",
        "fear_greed": "Fear and Greed", "dxy": "Dollar index", "us10y": "US 10-year", "spx": "S&P 500",
        "news_heading": "Three news items behind the day", "falsifiers_heading": "What would prove this wrong",
        "sources_heading": "Sources", "retrieved": "time retrieved, UTC",
        "method_heading": "How to read this report",
        "method_note": ("KZAI is a simulation that records what {n} artificial people, each with a life story and a "
                        "wallet, do after reading the same news every day. They are not real investors; the "
                        "figures describe the simulation, not the market."),
        "disclaimer": "Simulated research. Not investment advice.",
        "source_record": "Source: KZAI record, {population}.", "source_boundary": "Replay before {day}, live after.",
        "source_window": "Source: KZAI record, {days}.",
        "mail_subject": "Your report is ready: {title}", "mail_cta": "Open the full report",
        "mail_footer": "The PDF is attached. Simulated research, not investment advice.",
        "mail_unsubscribe": "Unsubscribe", "mail_chart_alt": "Price and the crowd's daily verdicts",
        "no_data": "no data",
    },
}


def lang_of(lang: str | None) -> str:
    return lang if lang in TEXT else "en"


def t(lang: str, key: str, **values: object) -> str:
    text = TEXT[lang_of(lang)][key]
    return text.format(**values) if values else text


def number(value: float, lang: str, decimals: int = 0) -> str:
    """1234567.8 -> '1.234.568' (tr) or '1,234,568' (en)."""
    text = f"{abs(value):,.{decimals}f}"
    if lang_of(lang) == "tr":
        text = text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return ("−" if value < 0 else "") + text


def usd(value: float | None, lang: str, decimals: int = 0) -> str:
    if value is None:
        return "—"
    return f"{number(value, lang, decimals)} $" if lang_of(lang) == "tr" else ("−" if value < 0 else "") + f"${number(abs(value), lang, decimals)}"


def pct(value: float | None, lang: str, decimals: int = 1, signed: bool = True) -> str:
    if value is None:
        return "—"
    sign = "−" if value < 0 else ("+" if signed and value > 0 else "")
    body = number(abs(value), lang, decimals)
    return f"{sign}%{body}" if lang_of(lang) == "tr" else f"{sign}{body}%"


def thousands(value: float, lang: str) -> str:
    """A dollar amount in thousands with its sign: -158234 -> '−158'."""
    k = round(value / 1000)
    return ("+" if k > 0 else "") + number(k, lang)


def compact_price(value: float, lang: str) -> str:
    """67881 -> '67,9k' (tr) or '67.9k' (en)."""
    return number(value / 1000, lang, 1) + "k"


def day_month(value: date | str, lang: str, long: bool = False) -> str:
    d = date.fromisoformat(value) if isinstance(value, str) else value
    names = (MONTHS_LONG if long else MONTHS)[lang_of(lang)]
    return f"{d.day} {names[d.month - 1]}"


def day_range(start: date | str, end: date | str, lang: str) -> str:
    """'9–13 Kasım' inside one month, '28 Eki – 3 Kas' across two."""
    a = date.fromisoformat(start) if isinstance(start, str) else start
    b = date.fromisoformat(end) if isinstance(end, str) else end
    if a == b:
        return day_month(a, lang, long=True)
    if (a.year, a.month) == (b.year, b.month):
        month = MONTHS_LONG[lang_of(lang)][b.month - 1]
        return f"{a.day}–{b.day} {month}" if lang_of(lang) == "tr" else f"{a.day}–{b.day} {month}"
    return f"{day_month(a, lang)} – {day_month(b, lang)}"


def full_date(value: date, lang: str) -> str:
    return f"{day_month(value, lang, long=True)} {value.year}"


def stamp(value: datetime, lang: str) -> str:
    return f"{day_month(value.date(), lang)} {value:%H:%M}"
