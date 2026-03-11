# BTCUSDT Daily Financial Report

> **Report date:** 2026-03-12  |  **Generated:** 2026-03-11T22:04:59.884125Z  |  **Lookback:** 30 days

---

## Executive Summary

Model sinyali: DOWN (81.4% güvenle). GÖZLENEN: BTC 2026-03-12 tarihinde $70,750 ile kapandı; net satış tarafı akışı gösterdi (buy_volume 249.96 vs sell_volume 296.14; buy/sell ratio 0.458) ve Parabolic SAR desteği yaklaşık $64,067 seviyesinin üzerinde, $71,612 intraday reddedilme seviyesinin altında kaldı. GÖRÜNÜM: Bir katalizör kaynaklı alım gelmediği sürece (bkz. ETF inflows), kısa vadede en az direnç yolu aşağı yönlüdür — marjinal uzun pozisyonları azaltın, kaldıraçlı uzun pozisyonları kısın ve yeni kısa pozisyonları taktiksel tahsise göre boyutlandırın; ta ki alım tarafı akışı ve genişleyen hacimle teyit edilmiş bir kapanış $71,612 üzerinde gerçekleşene kadar.

---

## Current Market Metrics

| Metric | Value |
| :--- | ---: |
| **Closing Price** | $70,750.00 |
| **Daily Change** | +0.16% |
| **Volume (BTC)** | 546 |
| **Volatility** | +0.39% |
| **Buy / Sell Ratio** | 0.458 |
| **Predicted Direction** | DOWN |
| **Model Confidence** | +81.35% |

---

## Market Overview

Günlük mum: open $70,634.96 | high $70,776.71 | low $70,499.94 | close $70,750. Gün içi aralık $276.77 (kapanışın 0.39%'u) — düşük gerçekleşen volatilite, teknik notlara göre 20-day std dev ~1,998 ile uyumlu. Hacim 546.09982 (units per snapshot) olup buy_volume 249.96012 vs sell_volume 296.1397 (B/S ratio 0.4577) — net satış tarafı akışı seansı domine etti. Fiyat $71,612 reddedilme zirvesinin altında, Parabolic SAR desteği $64,067'in üzerinde ve tekniklerde belirtilen $64k-$69.5k taban alanı içinde kalmaya devam ediyor. Trader ve bitcoin-özgü duyarlılık yapıcı (trader_sentiment 0.50; bitcoin_sentiment 0.55) iken Fed ve politika duyarlılığı nötr (0.0); bu durum kurumsal ETF akışlarının marjinal yön belirleyici girdi olduğu çapraz akımlar ortamı yaratıyor.

---

## Sentiment Analysis

Ayrışma: trader_sentiment (0.50) ve bitcoin_sentiment (0.55), toplam makro/politika duyarlılığını (fed_sentiment 0.0, politics_sentiment 0.0; overall_sentiment 0.49) geride bırakıyor. Tarihsel çıkarım: mikro (trader/varlık) duyarlılığı yapıcı iken makro/politika nötr-şahin aralığında olduğunda, fiyat rallileri makro kaynaklı dönüşlere karşı savunmasız kalır — sürdürülülebilir kırılmalardan ziyade bant içi işlem ve keskin gün içi düşüşler daha olasıdır. Kurumsal akış bugün belirleyici kovadır: ardışık spot-BTC ETF girişleri (snapshot notlarında Salı $250M ve destekleyici ETF akış raporları) tarihsel olarak talep tabanı sağlar ancak politika beklentileri sıkıştığında aşağı yönü engelleyememiştir (Perplexity Sonar makro bağlamı).

| Sentiment Bucket | Score |
| :--- | ---: |
| **Politics** | +0.00 |
| **Federal Reserve** | +0.00 |
| **Trader / Institutional** | +0.50 |
| **Bitcoin-Specific** | +0.55 |
| **Overall** | +0.49 |

---

## News & Macro Catalysts

Makro: Fed tutanakları veri bağımlı şahin bir eğilim ve yakın vadede indirim olasılıklarında azalma sinyali verdi; 10Y Treasury getirileri 4.32% seviyesine (+8bps) yükseldi ve ABD hisse senetleri zayıfladı — bu, BTC için $60k civarındaki yapısal desteklere doğru koşullu bir kuyruk riski oluşturuyor (Perplexity Sonar). Kurumsal akışlar: birçok rapor Mart ayında ETF girişlerinin sürdüğünü gösteriyor (KuCoin: "Bitcoin ETFs Record $458M Inflow in March 2026", Blockchain.News flash analysis) ve toparlanma anlatısını destekliyor; snapshot raw_news özelinde Salı günü $250M spot ETF girişi kaydedildi — bu birincil yapıcı katalizördür. On-chain ve düzenleyici maddeler snapshot'ta nötrdü. Net: ETF talebi yukarı yönlü opsiyonellik sağlarken, Fed'in şahin eğilimi asimetrik aşağı yönlü risk oluşturuyor.

---

## Prediction Outlook

Model: DOWN (0.8135 güvenle) bir sonraki seans için. Gerekçe: kapanış (en yüksek feature importance 0.1827) yakın zamandaki reddedilme ($71,612) altında olması, net satış tarafı akışı (buy/sell ratio 0.4577) ve yalnızca ölçülü yapıcı bitcoin/trader duyarlılığı ile birleşiyor. Sinyalin geçersizliği: günlük kapanış $71,612 üzerine ve alım tarafı akışı hakimiyeti ile (o seansta buy_volume > sell_volume) birlikte $69,500'ün intraday destek olarak geri kazanılması DOWN sinyalini ortadan kaldırır. Bu geçersizleme gerçekleşmediği sürece, $64k-$65k tabanına doğru bant genişlemesi aşağı beklenmelidir; savunmacı pozisyon boyutlarını artırın ve stop seviyelerini $69,500'ün intraday kırılmalarında belirleyin.

---

## Feature Drivers

1. Spot kapanış fiyatı (0.1827) — $70,750, $71,612 reddedilme zirvesinin altında kapandı; tarihsel olarak, yakın bir dağıtım zirvesinin altındaki kapanışlar hemen devam etmeye kıyasla geri çekilmeleri destekler.
2. Bitcoin-özgü duyarlılık (0.1352) — 0.55 yapıcıdır ve alım tarafı eğilimlerini destekler, ancak alım tarafı akışıyla teyit edilmediği sürece fiyat makro şoklarına karşı hassastır.
3. Toplam piyasa duyarlılığı (0.1341) — overall_sentiment 0.49 nötr-oldukça yapıcı aralığındadır; toplam duyarlılık trader-özgü iyimserliğin gerisinde kaldığında, çözülme konsolidasyon veya olumsuz makro verilerde satışlara eğilim gösterir.
4. Alım/satım akış oranı (0.1258) — 0.4577 bugünkü seansta net satış tarafı akışının hakim olduğunu gösteriyor; direnç bölgelerinde satış tarafı hakimiyeti tarihsel olarak kısa vadede %2-%6 arası düşüşlerden önce gelir.
5. Fed duyarlılığı (0.0925) — nötr snapshot, son şahin tutanakları maskelemektedir; veriye dayalı şahinlik BTC'nin aşağı yön korelasyonunu ABD faizleri ve hisse senetleriyle artırır ve makro yayınlara bağlı volatilite sıçraması olasılığını yükseltir.

---

## Risk Matrix

| Risk Factor | Likelihood | Impact | Monitoring Signal |
| :--- | :---: | :---: | :--- |
| CME BTC futures open interest (intraday) | Medium | High | Gün içinde OI'da hızlı düşüş >5% veya CME front-month üzerinde büyük, yoğun tasfiye işlemleri deleverage işaretidir; spot ile vadeli spreadleri arasındaki deltayı izleyin. |
| 2Y Treasury yield intraday repricing | Medium | High | Gün içinde 2Y getiride >10bps hareket veya bir makro yayınından sonraki 60 dakika içinde CME FedWatch'ta faiz indirim olasılıklarının tersine dönmesi. |
| Exchange net inflow spike (Glassnode / exchange balance change hourly) | Medium | Medium | Saatlik bazda exchange net pozisyon artışı >2,000 BTC veya tek bir cüzdandan custodial exchange'e >500 BTC transferi yoğun arz olarak işaretlenmelidir. |
| Spot-BTC ETF daily flow reversal | Low | High | Tek günlük ETF çıkışı >$300M veya üç günlük hareketli net çıkış; KuCoin / sektör akış raporları ve fon seviyesindeki NAV'ları izleyin. |
| Major macro print (CPI/Employment) surprises | Medium | High | ABD CPI/PPI/Nonfarm payrolls verilerinin konsensustan >2-sd sapma göstermesi; yayın sonrası ilk 30 dakika içinde DXY ve 2Y getirisinde >15bps'lik ani hareketler. |

---

## Scenarios

| Scenario | Price Target | Probability | Narrative |
| :---: | ---: | :---: | :--- |
| **Bull** | $71,612.00 | 20% | Kurumsal akışlar hızlanır (snapshot'ta not edilen Salı $250M ve Mart giriş raporlarının üzerinde çok günlük spot-BTC ETF girişleri). Fiyat $71,612 üzerinde kapanış yapar ve alım tarafı akışı hakimiyeti; $69,500 teyit edilmiş destek haline gelir ve BTC $71,612 dağıtım zirvesini yeniden test eder. Yukarı yön için breakout seansında buy_volume > sell_volume olmalı ve KuCoin/Blockchain.News tarafından desteklenen sürdürülebilir ETF talebi devam etmelidir. |
| **Base** | $69,500.00 | 30% | Bant içi konsolidasyon $69,500 direnç/destek pivotu ile $64k-$65k tabanı arasında sürer. Net satış tarafı akışı devam eder ancak ETF girişleri büyük bir teslimiyeti engeller; fiyat düşük gerçekleşen volatilite ile yatay seyreder ve makro katalizöre kadar bekler. Bu, snapshot teknikleriyle Parabolic SAR'ın $64,067 civarında tutulması ve on-chain sinyallerin nötr olmasına paraleldir. |
| **Bear** | $60,505.00 | 50% | Makro yeniden fiyatlanması hızlanır (Fed tutanaklarının şahin tonu risk-off tetikler; Perplexity Sonar daha sıkı politika risklerine işaret eder). BTC, satış tarafı hacminde genişleme ile $64k-$65k tabanının altına kırar (bugünkü net satış tarafı akışının bir yansıması) ve tekniklerde belirtilen $60,505 yapısal hedefine doğru Head & Shoulders kırılımı teyit edilir. ETF akışları satış baskısını absorbe edemez ve hızlı bir hareketle $60k bölgesine doğru ilerleme gerçekleşir. |

---

## Charts

### Price Structure & Volume

_30-day closing price with SMA(7), SMA(20), Bollinger Bands(20), and color-coded volume (green=up day, red=down day)._

![Price Structure & Volume](charts/price_volume.png)

### Sentiment Dashboard

_7-day trajectory for all 5 sentiment buckets: Overall, Bitcoin-specific, Trader/Institutional, Fed, and Politics. Shaded zones indicate constructive (>+0.2) and cautious (<-0.2) regimes._

![Sentiment Dashboard](charts/sentiment_trend.png)

### Feature Importance

_Top model drivers behind the latest daily prediction, color-coded by relative importance (dark red = highest). Human-readable feature labels shown._

![Feature Importance](charts/feature_importance.png)

### RSI Momentum Indicator

_14-day Relative Strength Index. Red segments = overbought (>70), green = oversold (<30), blue = neutral. Dashed reference lines at 30, 50, and 70._

![RSI Momentum Indicator](charts/rsi_indicator.png)

### Scenario Probability Outlook

_Probability distribution across Bull, Base, and Bear scenarios with associated price targets._

![Scenario Probability Outlook](charts/scenario_outlook.png)

---

## Data Quality Warnings

- Extraction failed for 1 source(s); partial summaries were used.

---

## Citations & Sources

| Source | Title | URL | Relevance Note |
| :--- | :--- | :--- | :--- |
| Perplexity Sonar | Global Macro Context 	6 2026-03-12 | perplexity://macro-context | Fed tutanaklarının şahin eğilimini, 10Y getirisinin 4.32% seviyesine yükselişini ve hisse senedi zayıflığını açıklar — daha sıkı politika ve yükselen risk-off senaryoları ile BTC'nin aşağı yön bağlantısı açısından yönlendirici öneme sahiptir. |
| kucoin.com | Bitcoin ETFs Record $458M Inflow in March 2026 | KuCoin | https://www.kucoin.com/news/flash/bitcoin-etfs-record-458m-inflow-in-march-2026 | Mart ayındaki kayda değer ETF girişlerine ilişkin destekleyici kanıt sağlar; snapshot'taki kurumsal akış argümanını doğrulayarak ETF talebinin kısa vadede BTC için marjinal destek olduğunu teyit eder. |
| ainvest.com | Bitcoin ETFs Add $568 Million Despite Late Outflow Streak in March 2026 | https://www.ainvest.com/news/bitcoin-etfs-add-568-million-late-outflow-streak-march-2026-2603/ | Mart ayındaki net pozitif kurumsal aktiviteyi gösteren ek bir ETF akışı okuması; yön itibarıyla ETF girişlerinin rallileri destekleyebileceğini ancak makro kaynaklı deleverajı karşılamayabileceğini destekler. |
| blockchain.news | Bitcoin ETF Net Flow Analysis: Key Insights from March 2026 Data | Flash News Detail | https://blockchain.news/flashnews/bitcoin-etf-net-flow-analysis-key-insights-from-march-2026-data?utm_source=openai | Snapshot'ta belirtilen günlük $250M girişini bağlamsallaştırmak ve ETF akış hızını kısa vadeli ana yön belirleyici olarak izleme gerekçesini desteklemek için kullanılan akış analiz parçası. |

> *For informational purposes only. Not financial advice.*
