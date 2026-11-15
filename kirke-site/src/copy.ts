export type Lang = 'en' | 'tr';

export interface Step {
  n: string;
  title: string;
  text: string;
}

export interface Copy {
  docTitle: string;
  langLabel: string;
  navSample: string;
  navHow: string;
  navCoins: string;
  eyebrow: string;
  h1: string;
  lede: string;
  statPeople: string;
  statPages: string;
  statDay: string;
  labelQuestion: string;
  placeholder: string;
  examples: string[];
  labelEmail: string;
  labelLang: string;
  weekly: string;
  consent: string;
  soonTag: string;
  submit: string;
  queue: string;
  chartAlt: string;
  chartFrom: string;
  chartTo: string;
  legendUp: string;
  legendDown: string;
  coinsEyebrow: string;
  coinsTitle: string;
  coinsBody: string;
  live: string;
  soon: string;
  sampleEyebrow: string;
  sampleTitle: string;
  sampleQuestion: string;
  pageA: string;
  pageAText: string;
  pageB: string;
  pageBText: string;
  pageC: string;
  pageCText: string;
  sampleOpen: string;
  p1: string;
  p2: string;
  p3: string;
  howEyebrow: string;
  howTitle: string;
  steps: Step[];
  isEyebrow: string;
  isTitle: string;
  does: string[];
  notEyebrow: string;
  notTitle: string;
  doesNot: string[];
  footKzai: string;
  footKirke: string;
  disclaimer: string;
}

export const copy: Record<Lang, Copy> = {
  en: {
    docTitle: 'Kirke · Ask the crowd',
    langLabel: 'Language',
    navSample: 'Sample report',
    navHow: 'How it works',
    navCoins: 'Coins',
    eyebrow: 'CROWD REPORT · BITCOIN',
    h1: 'Write your question. We ask the crowd.',
    lede: 'A three-page report, written for your question, from the daily record of 38 simulated investors and from market data. Free. It arrives by email.',
    statPeople: 'simulated people',
    statPages: 'pages per report',
    statDay: 'reports a day',
    labelQuestion: 'YOUR QUESTION',
    placeholder: 'BTC fell 10% in a week. Did the crowd panic?',
    examples: ['Who sold in this drop?', 'What is the crowd doing now?', 'How did this news move the crowd?'],
    labelEmail: 'EMAIL',
    labelLang: 'REPORT LANGUAGE',
    weekly: 'Also send me the weekly digest',
    consent: 'I agree that my email is kept to deliver this report. Unsubscribe any time.',
    soonTag: 'COMING SOON',
    submit: 'Coming soon',
    queue: 'Report requests open soon',
    chartAlt: 'Bitcoin close from 4 October to 13 November with the simulated crowd’s daily verdicts',
    chartFrom: '4 OCT · 86.5K',
    chartTo: '13 NOV · 67.9K',
    legendUp: 'crowd verdict: bullish',
    legendDown: 'crowd verdict: bearish',
    coinsEyebrow: 'ONE COIN TODAY, MORE TO COME',
    coinsTitle: 'Bitcoin has a crowd. The others are next.',
    coinsBody: 'Each coin gets its own 38 people, its own newspaper and its own record. Kirke answers only where a record exists, so today it answers for Bitcoin.',
    live: 'LIVE',
    soon: 'crowd not born yet',
    sampleEyebrow: 'SAMPLE REPORT',
    sampleTitle: 'The crowd was afraid, but it did not sell on the hardest days.',
    sampleQuestion: '“BTC fell 10% in a week. Did the crowd panic?”',
    pageA: 'The answer.',
    pageAText: 'A thesis, three findings, the price with the crowd’s daily verdicts.',
    pageB: 'The crowd.',
    pageBText: 'What they said against what they did, where the money went.',
    pageC: 'The context.',
    pageCText: 'Macro, the news behind the day, what would prove it wrong, every source.',
    sampleOpen: 'Open the sample report',
    p1: 'Sample report, page 1',
    p2: 'Sample report, page 2',
    p3: 'Sample report, page 3',
    howEyebrow: 'HOW IT WORKS',
    howTitle: 'One question in. One report out.',
    steps: [
      { n: '01', title: 'Leave your question', text: 'One question about Bitcoin and the crowd, and an email address.' },
      { n: '02', title: 'Confirm, join the queue', text: 'Click the link. Five reports are written a day, first come first served.' },
      { n: '03', title: 'Kirke reads the record', text: 'It goes through the KZAI record, the market and the news, and writes down the source of every number.' },
      { n: '04', title: 'The report arrives', text: 'A web page, a PDF and a short summary. Three pages, always the same layout.' },
    ],
    isEyebrow: 'WHAT KIRKE DOES',
    isTitle: 'It reads a record and shows its sources.',
    does: [
      'Answers one question with a three-page report.',
      'Its main source is the KZAI record; market data and news add context.',
      'Shows the source of every number and when it was retrieved.',
      'Writes the report in the language you asked in.',
    ],
    notEyebrow: 'WHAT KIRKE IS NOT',
    notTitle: 'It is not an advisor and not a chat.',
    doesNot: [
      'It never says buy or sell.',
      'It gives no personal advice.',
      'It does not chat: one question, one report.',
      'It never presents the simulated crowd as real investors.',
    ],
    footKzai: 'the record lives at kzai.org',
    footKirke: 'the report is Kirke’s',
    disclaimer: 'Simulated research. The crowd is a simulation, not real investors. Nothing here is investment advice.',
  },
  tr: {
    docTitle: 'Kirke · Kalabalığa sor',
    langLabel: 'Dil',
    navSample: 'Örnek rapor',
    navHow: 'Nasıl çalışır',
    navCoins: 'Coinler',
    eyebrow: 'KALABALIK RAPORU · BITCOIN',
    h1: 'Sorunu yaz. Kalabalığa soralım.',
    lede: '38 yapay yatırımcının her gün tutulan kaydından ve piyasa verisinden, sorduğun soruya özel üç sayfalık bir rapor. Ücretsiz. E-postana gelir.',
    statPeople: 'simüle kişi',
    statPages: 'sayfa rapor',
    statDay: 'rapor, günde',
    labelQuestion: 'SORUN',
    placeholder: 'BTC bir haftada %10 düştü. Kalabalık panikledi mi?',
    examples: ['Bu düşüşte kim sattı?', 'Kalabalık şu an ne yapıyor?', 'Şu haber kalabalığı nasıl etkiledi?'],
    labelEmail: 'E-POSTA',
    labelLang: 'RAPOR DİLİ',
    weekly: 'Haftalık özeti de gönder',
    consent: 'E-postamın bu raporu göndermek için saklanmasını kabul ediyorum. İstediğim an çıkarım.',
    soonTag: 'ÇOK YAKINDA',
    submit: 'Çok yakında',
    queue: 'Rapor istekleri çok yakında açılıyor',
    chartAlt: '4 Ekim’den 13 Kasım’a Bitcoin kapanışı ve simüle kalabalığın günlük kararları',
    chartFrom: '4 EKİ · 86,5K',
    chartTo: '13 KAS · 67,9K',
    legendUp: 'kalabalığın kararı: yükseliş',
    legendDown: 'kalabalığın kararı: düşüş',
    coinsEyebrow: 'BUGÜN TEK COIN, SIRADA DİĞERLERİ',
    coinsTitle: 'Bitcoin’in bir kalabalığı var. Sıra diğerlerinde.',
    coinsBody: 'Her coin kendi 38 kişisini, kendi gazetesini ve kendi kaydını alır. Kirke yalnızca kaydı olan yerde cevap verir; bugün bu Bitcoin.',
    live: 'CANLI',
    soon: 'kalabalığı henüz doğmadı',
    sampleEyebrow: 'ÖRNEK RAPOR',
    sampleTitle: 'Kalabalık korktu ama en sert düşüş günlerinde satmadı.',
    sampleQuestion: '“BTC bir haftada %10 düştü. Kalabalık panikledi mi?”',
    pageA: 'Cevap.',
    pageAText: 'Bir tez, üç bulgu, kalabalığın günlük kararlarıyla fiyat.',
    pageB: 'Kalabalık.',
    pageBText: 'Ne dediler, ne yaptılar; para nereye gitti.',
    pageC: 'Bağlam.',
    pageCText: 'Makro, günü taşıyan haberler, okumayı ne çürütür, her kaynak.',
    sampleOpen: 'Örnek raporu aç',
    p1: 'Örnek rapor, sayfa 1',
    p2: 'Örnek rapor, sayfa 2',
    p3: 'Örnek rapor, sayfa 3',
    howEyebrow: 'NASIL ÇALIŞIR',
    howTitle: 'Bir soru girer. Bir rapor çıkar.',
    steps: [
      { n: '01', title: 'Sorunu bırak', text: 'Bitcoin ve kalabalık hakkında tek bir soru, bir e-posta adresi.' },
      { n: '02', title: 'Onayla, sıraya gir', text: 'Bağlantıya tıkla. Günde beş rapor yazılır, sıra geliş saatine göredir.' },
      { n: '03', title: 'Kirke kaydı okur', text: 'KZAI kaydını, piyasayı ve haberleri tarar; her sayının kaynağını yazar.' },
      { n: '04', title: 'Rapor e-postana gelir', text: 'Web sayfası, PDF ve kısa bir özet. Üç sayfa, hep aynı düzen.' },
    ],
    isEyebrow: 'KIRKE NE YAPAR',
    isTitle: 'Bir kaydı okur, kaynağını gösterir.',
    does: [
      'Tek bir soruyu üç sayfalık raporla cevaplar.',
      'Ana kaynağı KZAI kaydıdır; piyasa ve haber bağlam için eklenir.',
      'Her sayının kaynağını ve alındığı saati gösterir.',
      'Raporu sorduğun dilde yazar.',
    ],
    notEyebrow: 'KIRKE NE DEĞİLDİR',
    notTitle: 'Danışman değildir, sohbet de etmez.',
    doesNot: [
      'Al ya da sat demez.',
      'Kişiye özel tavsiye vermez.',
      'Sohbet etmez: tek soru, tek rapor.',
      'Simüle kalabalığı gerçek yatırımcı gibi sunmaz.',
    ],
    footKzai: 'kayıt kzai.org’da',
    footKirke: 'rapor Kirke’nin',
    disclaimer: 'Simüle bir araştırmadır. Kalabalık bir simülasyondur, gerçek yatırımcı değildir. Buradaki hiçbir şey yatırım tavsiyesi değildir.',
  },
};
