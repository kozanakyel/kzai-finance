export type Lang = 'en' | 'tr';

export interface Step {
  n: string;
  title: string;
  text: string;
}

export interface Copy {
  docTitle: string;
  langLabel: string;
  navWeekly: string;
  navAsk: string;
  navHow: string;
  navCoins: string;
  eyebrow: string;
  h1: string;
  lede: string;
  readLatest: string;
  allIssues: string;
  statPeople: string;
  statWeek: string;
  statDay: string;
  labelQuestion: string;
  placeholder: string;
  examples: string[];
  labelEmail: string;
  labelLang: string;
  weekly: string;
  consent: string;
  submit: string;
  sending: string;
  deskNote: string;
  askOk: string;
  askOpen: string;
  askFull: string;
  askBusy: string;
  askClosed: string;
  askInvalid: string;
  askFailed: string;
  askNetwork: string;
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
  weeklyName: string;
  latest: string;
  issueWord: string;
  issueLanguage: string;
  weeklyBody: string;
  partA: string;
  partAText: string;
  partB: string;
  partBText: string;
  partC: string;
  partCText: string;
  readIssue: string;
  indexTitle: string;
  indexLede: string;
  howEyebrow: string;
  howTitle: string;
  steps: Step[];
  isEyebrow: string;
  isTitle: string;
  does: string[];
  notEyebrow: string;
  notTitle: string;
  doesNot: string[];
  stopTitle: string;
  stopBody: string;
  stopButton: string;
  stopDone: string;
  stopUnknown: string;
  stopFailed: string;
  backHome: string;
  footKzai: string;
  footKirke: string;
  disclaimer: string;
}

export const copy: Record<Lang, Copy> = {
  en: {
    docTitle: 'Kirke · A weekly letter on Bitcoin',
    langLabel: 'Language',
    navWeekly: 'Weekly',
    navAsk: 'Leave a question',
    navHow: 'How it works',
    navCoins: 'Coins',
    eyebrow: 'KIRKE WEEKLY · BITCOIN',
    h1: 'Each week, Bitcoin and its simulated crowd.',
    lede: 'Kirke Weekly is a research letter on Bitcoin. Its own source is the daily record of KZAI’s simulated crowd: 38 simulated investors, not real ones. Each issue sets that record beside real on-chain, ETF, derivatives and macro data.',
    readLatest: 'Read the latest issue',
    allIssues: 'All issues',
    statPeople: 'simulated people',
    statWeek: 'issue a week',
    statDay: 'questions a day',
    labelQuestion: 'YOUR QUESTION',
    placeholder: 'BTC fell 10% in a week. Did the simulated crowd panic?',
    examples: ['Who sold in this drop?', 'What is the crowd doing now?', 'How did this news move the crowd?'],
    labelEmail: 'EMAIL',
    labelLang: 'LANGUAGE OF YOUR QUESTION',
    weekly: 'Send me the weekly letter',
    consent: 'I agree that my question and email are stored so Kirke can reply to me.',
    submit: 'Leave the question',
    sending: 'Sending…',
    deskNote: 'A person at the desk reads every question. Nothing is answered automatically.',
    askOk: 'We have your question. We will get back to you within two days; we sent a confirmation to your email.',
    askOpen: 'This email already has a question waiting with us. We will get back on that one first.',
    askFull: 'The desk has taken its five questions for today. Your question was not saved; try again tomorrow.',
    askBusy: 'Too many tries in a short time. Wait a minute and try again.',
    askClosed: 'The desk is not taking questions right now. Your question was not saved.',
    askInvalid: 'Check the question (10 to 600 characters) and the email address.',
    askFailed: 'Something went wrong on our side. Your question was not saved; try again later.',
    askNetwork: 'We could not reach the desk. Your question was not sent; check your connection and try again.',
    chartAlt: 'Bitcoin close from 4 October to 13 November with the daily verdicts of KZAI’s simulated crowd',
    chartFrom: '4 OCT · 86.5K',
    chartTo: '13 NOV · 67.9K',
    legendUp: 'simulated crowd’s verdict: bullish',
    legendDown: 'simulated crowd’s verdict: bearish',
    coinsEyebrow: 'ONE COIN TODAY, MORE TO COME',
    coinsTitle: 'Bitcoin has a crowd. The others are next.',
    coinsBody: 'Each coin gets its own 38 simulated people, its own newspaper and its own record. Kirke writes only where a record exists, so today the weekly is about Bitcoin.',
    live: 'LIVE',
    soon: 'crowd not born yet',
    weeklyName: 'KIRKE WEEKLY',
    latest: 'LATEST ISSUE',
    issueWord: 'Issue',
    issueLanguage: 'The issue is in Turkish.',
    weeklyBody: 'One issue a week, in three parts. Every number carries its source and the time it was retrieved.',
    partA: 'The crowd.',
    partAText: 'What KZAI’s simulated crowd read and did that week.',
    partB: 'The market.',
    partBText: 'Real data: cost basis, capital flows, on-chain, derivatives, macro.',
    partC: 'Side by side.',
    partCText: 'Where the simulated crowd and the real market part ways.',
    readIssue: 'Read the issue',
    indexTitle: 'Every issue of the weekly',
    indexLede: 'A research letter on Bitcoin, once a week: the record of KZAI’s simulated crowd beside real market data. Not investment advice.',
    howEyebrow: 'HOW IT WORKS',
    howTitle: 'A record, real data, one letter a week.',
    steps: [
      { n: '01', title: 'KZAI keeps the record', text: '38 simulated investors read the market every day and trade a simulated wallet. KZAI writes each day down.' },
      { n: '02', title: 'Kirke sets it beside real data', text: 'On-chain, ETF, derivatives and macro data, with the source of every number.' },
      { n: '03', title: 'The weekly comes out', text: 'One issue a week, on this site, open to everyone.' },
      { n: '04', title: 'You can leave a question', text: 'A person at the desk reads it and gets back to you within two days. Some questions get a short reply by mail, some are answered in the weekly.' },
    ],
    isEyebrow: 'WHAT KIRKE DOES',
    isTitle: 'It reads a record and shows its sources.',
    does: [
      'Publishes one research letter a week on Bitcoin.',
      'Its own source is the record of KZAI’s simulated crowd; real on-chain, ETF, derivatives and macro data stand beside it.',
      'Shows the source of every number and when it was retrieved.',
      'Takes questions: a person reads each one and gets back within two days.',
    ],
    notEyebrow: 'WHAT KIRKE IS NOT',
    notTitle: 'It is not an advisor and not a chat.',
    doesNot: [
      'It never says buy or sell.',
      'It gives no personal advice.',
      'It does not answer automatically, and it does not promise a separate report for each question.',
      'It never presents KZAI’s simulated crowd as real investors.',
    ],
    stopTitle: 'Stop mails from Kirke',
    stopBody: 'Press the button and this address gets no more mail from Kirke: no weekly letter, and your open question is closed.',
    stopButton: 'Stop these mails',
    stopDone: 'Done. You will get no more mail from Kirke.',
    stopUnknown: 'This link is not valid. Open the link in the mail again.',
    stopFailed: 'It did not work this time. Nothing was changed; try again later.',
    backHome: 'Back to the home page',
    footKzai: 'the record lives at kzai.org',
    footKirke: 'the letter is Kirke’s',
    disclaimer: 'Simulated research. The crowd is KZAI’s simulation, not real investors. Nothing here is investment advice.',
  },
  tr: {
    docTitle: 'Kirke · Haftalık Bitcoin mektubu',
    langLabel: 'Dil',
    navWeekly: 'Haftalık',
    navAsk: 'Soru bırak',
    navHow: 'Nasıl çalışır',
    navCoins: 'Coinler',
    eyebrow: 'KIRKE HAFTALIK · BITCOIN',
    h1: 'Her hafta Bitcoin ve simüle kalabalığı.',
    lede: 'Kirke Haftalık, Bitcoin üzerine haftalık bir araştırma mektubudur. Kendi kaynağı KZAI’nin simüle kalabalığının günlük kaydıdır: 38 yapay yatırımcı, gerçek kişiler değil. Her sayı bu kaydı gerçek zincir üstü, ETF, türev ve makro verisinin yanına koyar.',
    readLatest: 'Son sayıyı oku',
    allIssues: 'Tüm sayılar',
    statPeople: 'simüle kişi',
    statWeek: 'sayı, haftada',
    statDay: 'soru, günde',
    labelQuestion: 'SORUN',
    placeholder: 'BTC bir haftada %10 düştü. Simüle kalabalık panikledi mi?',
    examples: ['Bu düşüşte kim sattı?', 'Kalabalık şu an ne yapıyor?', 'Şu haber kalabalığı nasıl etkiledi?'],
    labelEmail: 'E-POSTA',
    labelLang: 'SORUNUN DİLİ',
    weekly: 'Haftalık mektubu da gönder',
    consent: 'Sorumun ve e-postamın, bana dönülebilmesi için saklanmasını kabul ediyorum.',
    submit: 'Soruyu bırak',
    sending: 'Gönderiliyor…',
    deskNote: 'Her soruyu masadaki bir kişi okur. Hiçbir soru otomatik cevaplanmaz.',
    askOk: 'Sorunu aldık. İki gün içinde sana dönüyoruz; e-postana bir onay gönderdik.',
    askOpen: 'Bu e-posta adresinin bizde bekleyen bir sorusu var. Önce ona döneceğiz.',
    askFull: 'Masa bugünkü beş sorusunu aldı. Sorun kaydedilmedi; yarın yeniden dene.',
    askBusy: 'Kısa sürede çok fazla deneme oldu. Bir dakika bekleyip yeniden dene.',
    askClosed: 'Masa şu an soru almıyor. Sorun kaydedilmedi.',
    askInvalid: 'Soruyu (10–600 karakter) ve e-posta adresini kontrol et.',
    askFailed: 'Bizim tarafta bir sorun çıktı. Sorun kaydedilmedi; daha sonra yeniden dene.',
    askNetwork: 'Masaya ulaşamadık. Sorun gönderilmedi; bağlantını kontrol edip yeniden dene.',
    chartAlt: '4 Ekim’den 13 Kasım’a Bitcoin kapanışı ve KZAI’nin simüle kalabalığının günlük kararları',
    chartFrom: '4 EKİ · 86,5K',
    chartTo: '13 KAS · 67,9K',
    legendUp: 'simüle kalabalığın kararı: yükseliş',
    legendDown: 'simüle kalabalığın kararı: düşüş',
    coinsEyebrow: 'BUGÜN TEK COIN, SIRADA DİĞERLERİ',
    coinsTitle: 'Bitcoin’in bir kalabalığı var. Sıra diğerlerinde.',
    coinsBody: 'Her coin kendi 38 simüle kişisini, kendi gazetesini ve kendi kaydını alır. Kirke yalnızca kaydı olan yerde yazar; bugün haftalık yalnızca Bitcoin’i anlatıyor.',
    live: 'CANLI',
    soon: 'kalabalığı henüz doğmadı',
    weeklyName: 'KIRKE HAFTALIK',
    latest: 'SON SAYI',
    issueWord: 'Sayı',
    issueLanguage: '',
    weeklyBody: 'Haftada bir sayı, üç bölüm. Her rakamın kaynağı ve alındığı saat yanında yazar.',
    partA: 'Kalabalık.',
    partAText: 'KZAI’nin simüle kalabalığı o hafta ne okudu, ne yaptı.',
    partB: 'Piyasa.',
    partBText: 'Gerçek veriler: maliyet, sermaye, zincir, türev, makro.',
    partC: 'İkisi yan yana.',
    partCText: 'Simüle kalabalık ile gerçek piyasa nerede ayrışıyor.',
    readIssue: 'Sayıyı oku',
    indexTitle: 'Haftalığın bütün sayıları',
    indexLede: 'Haftada bir, Bitcoin üzerine araştırma mektubu: KZAI’nin simüle kalabalığının kaydı, gerçek piyasa verisinin yanında. Yatırım tavsiyesi değildir.',
    howEyebrow: 'NASIL ÇALIŞIR',
    howTitle: 'Bir kayıt, gerçek veri, haftada bir mektup.',
    steps: [
      { n: '01', title: 'KZAI kaydı tutar', text: '38 yapay yatırımcı her gün piyasayı okur ve simüle bir cüzdanla işlem yapar. KZAI her günü kayda geçirir.' },
      { n: '02', title: 'Kirke kaydı gerçek verinin yanına koyar', text: 'Zincir üstü, ETF, türev ve makro verisi; her rakamın kaynağıyla birlikte.' },
      { n: '03', title: 'Haftalık yayımlanır', text: 'Haftada bir sayı, bu sitede, herkese açık.' },
      { n: '04', title: 'Soru bırakabilirsin', text: 'Soruyu masadaki bir kişi okur ve iki gün içinde sana döner. Bazı sorular kısa bir e-postayla, bazıları haftalıkta cevaplanır.' },
    ],
    isEyebrow: 'KIRKE NE YAPAR',
    isTitle: 'Bir kaydı okur, kaynağını gösterir.',
    does: [
      'Haftada bir, Bitcoin üzerine bir araştırma mektubu yayımlar.',
      'Kendi kaynağı KZAI’nin simüle kalabalığının kaydıdır; gerçek zincir üstü, ETF, türev ve makro verisi onun yanında durur.',
      'Her rakamın kaynağını ve alındığı saati gösterir.',
      'Soru alır: her soruyu bir kişi okur ve iki gün içinde döner.',
    ],
    notEyebrow: 'KIRKE NE DEĞİLDİR',
    notTitle: 'Danışman değildir, sohbet de etmez.',
    doesNot: [
      'Al ya da sat demez.',
      'Kişiye özel tavsiye vermez.',
      'Otomatik cevap vermez; her soruya ayrı bir rapor sözü de vermez.',
      'KZAI’nin simüle kalabalığını gerçek yatırımcı gibi sunmaz.',
    ],
    stopTitle: 'Kirke’den posta alma',
    stopBody: 'Düğmeye bastığında bu adrese Kirke’den bir daha posta gelmez: haftalık mektup gönderilmez, bekleyen sorun da kapatılır.',
    stopButton: 'Bir daha posta alma',
    stopDone: 'Tamam. Kirke’den artık posta almayacaksın.',
    stopUnknown: 'Bu bağlantı geçerli değil. Postadaki bağlantıyı yeniden aç.',
    stopFailed: 'Bu sefer olmadı. Hiçbir şey değişmedi; daha sonra yeniden dene.',
    backHome: 'Ana sayfaya dön',
    footKzai: 'kayıt kzai.org’da',
    footKirke: 'mektup Kirke’nin',
    disclaimer: 'Simüle bir araştırmadır. Kalabalık KZAI’nin simülasyonudur, gerçek yatırımcı değildir. Buradaki hiçbir şey yatırım tavsiyesi değildir.',
  },
};
