// Conta de demonstração nos idiomas que entraram depois (hi, ar, fr, bn, ru, id, de). Mesmo roteiro e mesmos números do
// demo.js, com nomes e textos de cada lugar. O demo.js junta estes dados aos dele.

const PRO = { hi: 'राहुल शर्मा', ar: 'أحمد منصور', fr: 'Julien Moreau', bn: 'রহিম আহমেদ', ru: 'Иван Петров', id: 'Budi Santoso', de: 'Jonas Becker' };

// mesma ordem, pesos e sexos do demo.js (o primeiro é a aluna em destaque)
const P = [72.4, 78.0, 69.8, 84.1, 61.5, 90.3, 58.9, 96.2, 64.0, 71.7, 80.5, 74.2, 56.3, 88.0];
const S = ['F', 'M', 'F', 'M', 'F', 'M', 'F', 'M', 'F', 'M', 'F', 'M', 'F', 'M'];
// objetivos na mesma sequência do demo.js: emag, hiper, emag, hiper, cond, força, def, emag, saúde, hiper, emag, corrida, def, saúde
const OBJ = {
  hi: ['वज़न घटाना', 'मसल गेन', 'कंडीशनिंग', 'ताकत', 'टोनिंग', 'सेहत', 'दौड़'],
  ar: ['خسارة الدهون', 'بناء العضلات', 'اللياقة', 'القوة', 'شد الجسم', 'الصحة', 'الجري'],
  fr: ['Perte de gras', 'Prise de muscle', 'Condition physique', 'Force', 'Tonification', 'Santé', 'Course à pied'],
  bn: ['ওজন কমানো', 'পেশি বৃদ্ধি', 'কন্ডিশনিং', 'শক্তি', 'টোনিং', 'স্বাস্থ্য', 'দৌড়'],
  ru: ['Похудение', 'Набор массы', 'Выносливость', 'Сила', 'Рельеф', 'Здоровье', 'Бег'],
  id: ['Turun lemak', 'Tambah otot', 'Kebugaran', 'Kekuatan', 'Pengencangan', 'Kesehatan', 'Lari'],
  de: ['Fettabbau', 'Muskelaufbau', 'Kondition', 'Kraft', 'Straffung', 'Gesundheit', 'Laufen'],
};
const SEQ = [0, 1, 0, 1, 2, 3, 4, 0, 5, 1, 0, 6, 4, 5];
const NOMES = {
  hi: ['प्रिया वर्मा', 'अर्जुन सिंह', 'नेहा गुप्ता', 'रोहित मेहता', 'अंजलि राव', 'विक्रम चौहान', 'पूजा अय्यर', 'करण मल्होत्रा', 'स्नेहा जोशी', 'आदित्य कुमार', 'कविता नायर', 'सौरभ पटेल', 'रिया कपूर', 'अमित देसाई'],
  ar: ['سارة الحسن', 'عمر خليل', 'ليلى حداد', 'يوسف سالم', 'نور عيسى', 'خالد ناصر', 'مريم فاروق', 'طارق عادل', 'هدى سعيد', 'كريم يوسف', 'رنا مراد', 'زياد حمدي', 'دينا كمال', 'سامي رشيد'],
  fr: ['Camille Laurent', 'Hugo Martin', 'Léa Dubois', 'Thomas Bernard', 'Chloé Petit', 'Nicolas Durand', 'Manon Leroy', 'Antoine Girard', 'Sarah Lefèvre', 'Maxime Roux', 'Julie Fournier', 'Romain Bonnet', 'Inès Mercier', 'Pierre Lambert'],
  bn: ['নুসরাত জাহান', 'তানভীর হাসান', 'সাদিয়া ইসলাম', 'রাকিব হোসেন', 'ফারহানা আক্তার', 'মাহমুদ করিম', 'তাসনিম রহমান', 'আরিফ চৌধুরী', 'শারমিন সুলতানা', 'ইমরান খান', 'রুমানা পারভীন', 'সাকিব আল আমিন', 'মিম আক্তার', 'জাহিদ হাসান'],
  ru: ['Анна Смирнова', 'Дмитрий Иванов', 'Екатерина Козлова', 'Алексей Морозов', 'Ольга Новикова', 'Сергей Волков', 'Мария Соколова', 'Андрей Лебедев', 'Наталья Попова', 'Максим Кузнецов', 'Елена Васильева', 'Павел Фёдоров', 'Юлия Михайлова', 'Николай Орлов'],
  id: ['Siti Rahma', 'Andi Pratama', 'Dewi Lestari', 'Rizky Saputra', 'Putri Ayu', 'Agus Setiawan', 'Nur Aini', 'Fajar Nugroho', 'Intan Permata', 'Dimas Wijaya', 'Ratna Sari', 'Yoga Prasetyo', 'Maya Anggraini', 'Hendra Gunawan'],
  de: ['Lena Schmidt', 'Lukas Müller', 'Hannah Fischer', 'Felix Wagner', 'Mia Schneider', 'Tobias Hoffmann', 'Laura Koch', 'Jan Richter', 'Sophie Klein', 'Paul Wolf', 'Julia Neumann', 'Tim Schwarz', 'Lea Zimmermann', 'Florian Braun'],
};
const ALUNOS = Object.fromEntries(Object.keys(NOMES).map(l => [l, NOMES[l].map((n, i) => [n, OBJ[l][SEQ[i]], P[i], S[i]])]));

const TEXTOS = {
  hi: {
    feedback: ['शानदार हफ़्ता! वीकेंड पर भी डाइट फ़ॉलो की।', 'स्क्वाट में वज़न बढ़ाया, अच्छा लगा।', 'क्या दोपहर के खाने में चावल की जगह शकरकंद ले सकती हूँ?'],
    dor_local: 'दायाँ कंधा', dor_obs: 'शोल्डर प्रेस के आखिरी सेट में दर्द हुआ।',
    diario: ['बाहर लंच: सलाद और ग्रिल्ड चिकन', 'शाम का स्नैक: ओट्स के साथ दही', 'डिनर: सब्ज़ियों वाला ऑमलेट'],
  },
  ar: {
    feedback: ['أسبوع رائع! التزمت بالنظام الغذائي حتى في عطلة نهاية الأسبوع.', 'زدت الوزن في السكوات وشعرت بقوة.', 'هل يمكنني استبدال أرز الغداء بالبطاطا الحلوة؟'],
    dor_local: 'الكتف الأيمن', dor_obs: 'شعرت بألم في ضغط الكتف في المجموعة الأخيرة.',
    diario: ['غداء خارج المنزل: سلطة ودجاج مشوي', 'وجبة العصر: زبادي مع شوفان', 'العشاء: عجة بالخضار'],
  },
  fr: {
    feedback: ['Super semaine ! J\'ai suivi le plan même le week-end.', 'J\'ai augmenté la charge au squat, je me suis senti fort.', 'Je peux remplacer le riz du déjeuner par de la patate douce ?'],
    dor_local: 'Épaule droite', dor_obs: 'Douleur au développé épaules, dernière série.',
    diario: ['Déjeuner dehors : salade et poulet grillé', 'Goûter : yaourt et flocons d\'avoine', 'Dîner : omelette aux légumes'],
  },
  bn: {
    feedback: ['দারুণ সপ্তাহ! সপ্তাহান্তেও ডায়েট মেনে চলেছি।', 'স্কোয়াটে ওজন বাড়িয়েছি, ভালো লেগেছে।', 'দুপুরের ভাতের বদলে কি মিষ্টি আলু খেতে পারি?'],
    dor_local: 'ডান কাঁধ', dor_obs: 'শোল্ডার প্রেসের শেষ সেটে ব্যথা হয়েছে।',
    diario: ['বাইরে দুপুরের খাবার: সালাদ ও গ্রিলড চিকেন', 'বিকেলের নাস্তা: ওটসসহ দই', 'রাতের খাবার: সবজির অমলেট'],
  },
  ru: {
    feedback: ['Отличная неделя! Держалась плана даже на выходных.', 'Добавил вес в приседе, ощущения отличные.', 'Можно заменить рис в обед на батат?'],
    dor_local: 'Правое плечо', dor_obs: 'Болело в жиме над головой на последнем подходе.',
    diario: ['Обед вне дома: салат и курица гриль', 'Полдник: йогурт с овсянкой', 'Ужин: омлет с овощами'],
  },
  id: {
    feedback: ['Minggu yang luar biasa! Aku tetap ikut diet bahkan di akhir pekan.', 'Beban squat naik, rasanya kuat.', 'Boleh nasi makan siang diganti ubi jalar?'],
    dor_local: 'Bahu kanan', dor_obs: 'Sakit saat shoulder press, set terakhir.',
    diario: ['Makan siang di luar: salad dan ayam panggang', 'Camilan sore: yogurt dengan oat', 'Makan malam: omelet sayur'],
  },
  de: {
    feedback: ['Super Woche! Ich habe den Plan sogar am Wochenende durchgezogen.', 'Mehr Gewicht bei den Kniebeugen, fühlte sich stark an.', 'Kann ich den Reis beim Mittagessen gegen Süßkartoffel tauschen?'],
    dor_local: 'Rechte Schulter', dor_obs: 'Schmerzen beim Schulterdrücken im letzten Satz.',
    diario: ['Mittagessen auswärts: Salat und gegrilltes Hähnchen', 'Nachmittagssnack: Joghurt mit Haferflocken', 'Abendessen: Gemüseomelett'],
  },
};

// nomes dos alimentos da TACO em cada idioma (os termos de intolerância do comum.js procuram "iogurte/queijo" nestes nomes)
const ALIMENTOS = {
  'Ovo, de galinha, inteiro, cozido/10minutos': { hi: 'उबला अंडा', ar: 'بيض مسلوق', fr: 'Œuf entier, dur', bn: 'সেদ্ধ ডিম', ru: 'Яйцо варёное', id: 'Telur rebus', de: 'Ei, hart gekocht' },
  'Pão, trigo, forma, integral': { hi: 'होल व्हीट ब्रेड', ar: 'خبز القمح الكامل', fr: 'Pain de mie complet', bn: 'হোল হুইট পাউরুটি', ru: 'Хлеб цельнозерновой', id: 'Roti gandum utuh', de: 'Vollkorntoast' },
  'Mamão, Papaia, cru': { hi: 'पपीता', ar: 'بابايا', fr: 'Papaye crue', bn: 'পেঁপে', ru: 'Папайя', id: 'Pepaya', de: 'Papaya, roh' },
  'Iogurte, natural, desnatado': { hi: 'फ़ैट-फ़्री सादा दही', ar: 'زبادي طبيعي خالي الدسم', fr: 'Yaourt nature 0 %', bn: 'ফ্যাট-ফ্রি টক দই', ru: 'Йогурт натуральный обезжиренный', id: 'Yogurt plain rendah lemak', de: 'Magerjoghurt natur' },
  'Aveia, flocos, crua': { hi: 'ओट्स', ar: 'شوفان', fr: "Flocons d'avoine", bn: 'ওটস', ru: 'Овсяные хлопья', id: 'Oat', de: 'Haferflocken' },
  'Banana, prata, crua': { hi: 'केला', ar: 'موز', fr: 'Banane', bn: 'কলা', ru: 'Банан', id: 'Pisang', de: 'Banane' },
  'Arroz, integral, cozido': { hi: 'ब्राउन राइस (पका)', ar: 'أرز بني مطبوخ', fr: 'Riz complet cuit', bn: 'ব্রাউন রাইস (রান্না)', ru: 'Рис бурый варёный', id: 'Nasi merah', de: 'Naturreis, gekocht' },
  'Feijão, carioca, cozido': { hi: 'राजमा (पका)', ar: 'فاصوليا مطبوخة', fr: 'Haricots pinto cuits', bn: 'রাজমা (রান্না)', ru: 'Фасоль пинто варёная', id: 'Kacang pinto rebus', de: 'Pintobohnen, gekocht' },
  'Frango, peito, sem pele, grelhado': { hi: 'ग्रिल्ड चिकन ब्रेस्ट', ar: 'صدر دجاج مشوي', fr: 'Blanc de poulet grillé', bn: 'গ্রিলড চিকেন ব্রেস্ট', ru: 'Куриная грудка гриль', id: 'Dada ayam panggang', de: 'Hähnchenbrust, gegrillt' },
  'Brócolis, cozido': { hi: 'ब्रोकली (उबली)', ar: 'بروكلي مسلوق', fr: 'Brocoli cuit', bn: 'ব্রকলি (সেদ্ধ)', ru: 'Брокколи варёная', id: 'Brokoli rebus', de: 'Brokkoli, gekocht' },
  'Azeite, de oliva, extra virgem': { hi: 'एक्स्ट्रा वर्जिन ऑलिव ऑयल', ar: 'زيت زيتون بكر ممتاز', fr: "Huile d'olive vierge extra", bn: 'এক্সট্রা ভার্জিন অলিভ অয়েল', ru: 'Оливковое масло extra virgin', id: 'Minyak zaitun extra virgin', de: 'Natives Olivenöl extra' },
  'Batata, doce, cozida': { hi: 'शकरकंद (उबला)', ar: 'بطاطا حلوة مسلوقة', fr: 'Patate douce cuite', bn: 'মিষ্টি আলু (সেদ্ধ)', ru: 'Батат варёный', id: 'Ubi jalar rebus', de: 'Süßkartoffel, gekocht' },
  'Carne, bovina, patinho, sem gordura, grelhado': { hi: 'लीन बीफ़ (ग्रिल्ड)', ar: 'لحم بقري قليل الدهن مشوي', fr: 'Bœuf maigre grillé', bn: 'চর্বিহীন গরুর মাংস (গ্রিলড)', ru: 'Говядина постная гриль', id: 'Daging sapi tanpa lemak panggang', de: 'Mageres Rindfleisch, gegrillt' },
  'Queijo, minas, frescal': { hi: 'ताज़ा पनीर', ar: 'جبن أبيض طازج', fr: 'Fromage frais', bn: 'তাজা পনির', ru: 'Сыр мягкий свежий', id: 'Keju segar', de: 'Frischkäse, weiß' },
  'Alface, crespa, crua': { hi: 'सलाद पत्ता', ar: 'خس', fr: 'Laitue', bn: 'লেটুস', ru: 'Салат листовой', id: 'Selada', de: 'Kopfsalat' },
  'Tomate, com semente, cru': { hi: 'टमाटर', ar: 'طماطم', fr: 'Tomate', bn: 'টমেটো', ru: 'Помидор', id: 'Tomat', de: 'Tomate' },
};

// títulos das refeições, na ordem do demo.js
const REFEICOES = [
  { hi: 'नाश्ता', ar: 'الفطور', fr: 'Petit-déjeuner', bn: 'সকালের নাস্তা', ru: 'Завтрак', id: 'Sarapan', de: 'Frühstück' },
  { hi: 'सुबह का स्नैक', ar: 'وجبة خفيفة صباحية', fr: 'Collation du matin', bn: 'সকালের হালকা খাবার', ru: 'Второй завтрак', id: 'Camilan pagi', de: 'Vormittagssnack' },
  { hi: 'दोपहर का खाना', ar: 'الغداء', fr: 'Déjeuner', bn: 'দুপুরের খাবার', ru: 'Обед', id: 'Makan siang', de: 'Mittagessen' },
  { hi: 'शाम का स्नैक', ar: 'وجبة العصر', fr: 'Goûter', bn: 'বিকেলের নাস্তা', ru: 'Полдник', id: 'Camilan sore', de: 'Nachmittagssnack' },
  { hi: 'रात का खाना', ar: 'العشاء', fr: 'Dîner', bn: 'রাতের খাবার', ru: 'Ужин', id: 'Makan malam', de: 'Abendessen' },
];

const B = (titulo, foco, exercicios) => ({ titulo, foco, exercicios });
const FICHA = {
  hi: [
    B('वर्कआउट A', 'निचला शरीर', [['बारबेल स्क्वाट', 4, '8-10', '90s'], ['45° लेग प्रेस', 4, '10-12', '90s'], ['लेग एक्सटेंशन', 3, '12-15', '60s'], ['डंबल RDL', 3, '10-12', '60s'], ['खड़े होकर काफ़ रेज़', 4, '15', '45s']]),
    B('वर्कआउट B', 'ऊपरी शरीर', [['डंबल बेंच प्रेस', 4, '8-10', '90s'], ['लैट पुलडाउन', 4, '10-12', '90s'], ['सीटेड केबल रो', 3, '10-12', '60s'], ['लेटरल रेज़', 3, '12-15', '45s'], ['ट्राइसेप्स पुशडाउन', 3, '12-15', '45s']]),
    B('वर्कआउट C', 'पूरा शरीर + कार्डियो', [['रोमानियन डेडलिफ़्ट', 4, '8-10', '90s'], ['डंबल लंज', 3, 'हर पैर 10', '60s'], ['बेंट-ओवर रो', 3, '10-12', '60s'], ['प्लैंक', 3, '40s', '30s'], ['साइकिल इंटरवल', 1, '15 मि.', '-']]),
  ],
  ar: [
    B('التمرين A', 'الجزء السفلي', [['سكوات بالبار', 4, '8-10', '90s'], ['مكبس الساقين 45°', 4, '10-12', '90s'], ['تمديد الساقين', 3, '12-15', '60s'], ['رفعة رومانية بالدمبل', 3, '10-12', '60s'], ['رفع السمانة وقوفًا', 4, '15', '45s']]),
    B('التمرين B', 'الجزء العلوي', [['ضغط البنش بالدمبل', 4, '8-10', '90s'], ['سحب أمامي', 4, '10-12', '90s'], ['تجديف بالكابل جلوسًا', 3, '10-12', '60s'], ['رفع جانبي', 3, '12-15', '45s'], ['دفع الترايسبس بالكابل', 3, '12-15', '45s']]),
    B('التمرين C', 'الجسم كاملًا + كارديو', [['رفعة رومانية', 4, '8-10', '90s'], ['طعن بالدمبل', 3, '10 لكل رجل', '60s'], ['تجديف منحنٍ', 3, '10-12', '60s'], ['بلانك', 3, '40s', '30s'], ['دراجة متقطعة', 1, '15 د', '-']]),
  ],
  fr: [
    B('Séance A', 'Bas du corps', [['Squat barre', 4, '8-10', '90s'], ['Presse à cuisses 45°', 4, '10-12', '90s'], ['Leg extension', 3, '12-15', '60s'], ['Soulevé de terre roumain haltères', 3, '10-12', '60s'], ['Mollets debout', 4, '15', '45s']]),
    B('Séance B', 'Haut du corps', [['Développé couché haltères', 4, '8-10', '90s'], ['Tirage vertical', 4, '10-12', '90s'], ['Rowing assis à la poulie', 3, '10-12', '60s'], ['Élévations latérales', 3, '12-15', '45s'], ['Extension triceps poulie', 3, '12-15', '45s']]),
    B('Séance C', 'Corps entier + cardio', [['Soulevé de terre roumain', 4, '8-10', '90s'], ['Fentes haltères', 3, '10 par jambe', '60s'], ['Rowing buste penché', 3, '10-12', '60s'], ['Gainage', 3, '40s', '30s'], ['Vélo fractionné', 1, '15 min', '-']]),
  ],
  bn: [
    B('ওয়ার্কআউট A', 'নিচের শরীর', [['বারবেল স্কোয়াট', 4, '8-10', '90s'], ['45° লেগ প্রেস', 4, '10-12', '90s'], ['লেগ এক্সটেনশন', 3, '12-15', '60s'], ['ডাম্বেল RDL', 3, '10-12', '60s'], ['দাঁড়িয়ে কাফ রেইজ', 4, '15', '45s']]),
    B('ওয়ার্কআউট B', 'ওপরের শরীর', [['ডাম্বেল বেঞ্চ প্রেস', 4, '8-10', '90s'], ['ল্যাট পুলডাউন', 4, '10-12', '90s'], ['সিটেড কেবল রো', 3, '10-12', '60s'], ['ল্যাটারাল রেইজ', 3, '12-15', '45s'], ['ট্রাইসেপস পুশডাউন', 3, '12-15', '45s']]),
    B('ওয়ার্কআউট C', 'পুরো শরীর + কার্ডিও', [['রোমানিয়ান ডেডলিফট', 4, '8-10', '90s'], ['ডাম্বেল লাঞ্জ', 3, 'প্রতি পায়ে 10', '60s'], ['বেন্ট-ওভার রো', 3, '10-12', '60s'], ['প্ল্যাঙ্ক', 3, '40s', '30s'], ['সাইকেল ইন্টারভাল', 1, '15 মি.', '-']]),
  ],
  ru: [
    B('Тренировка A', 'Низ тела', [['Приседания со штангой', 4, '8-10', '90s'], ['Жим ногами 45°', 4, '10-12', '90s'], ['Разгибание ног', 3, '12-15', '60s'], ['Румынская тяга с гантелями', 3, '10-12', '60s'], ['Подъём на носки стоя', 4, '15', '45s']]),
    B('Тренировка B', 'Верх тела', [['Жим гантелей лёжа', 4, '8-10', '90s'], ['Тяга верхнего блока', 4, '10-12', '90s'], ['Тяга нижнего блока', 3, '10-12', '60s'], ['Махи в стороны', 3, '12-15', '45s'], ['Разгибание рук на блоке', 3, '12-15', '45s']]),
    B('Тренировка C', 'Всё тело + кардио', [['Румынская тяга', 4, '8-10', '90s'], ['Выпады с гантелями', 3, 'по 10', '60s'], ['Тяга в наклоне', 3, '10-12', '60s'], ['Планка', 3, '40s', '30s'], ['Велосипед, интервалы', 1, '15 мин', '-']]),
  ],
  id: [
    B('Latihan A', 'Tubuh bawah', [['Squat barbel', 4, '8-10', '90s'], ['Leg press 45°', 4, '10-12', '90s'], ['Leg extension', 3, '12-15', '60s'], ['RDL dumbel', 3, '10-12', '60s'], ['Calf raise berdiri', 4, '15', '45s']]),
    B('Latihan B', 'Tubuh atas', [['Bench press dumbel', 4, '8-10', '90s'], ['Lat pulldown', 4, '10-12', '90s'], ['Seated cable row', 3, '10-12', '60s'], ['Lateral raise', 3, '12-15', '45s'], ['Triceps pushdown', 3, '12-15', '45s']]),
    B('Latihan C', 'Seluruh tubuh + kardio', [['Romanian deadlift', 4, '8-10', '90s'], ['Lunge dumbel', 3, '10 per kaki', '60s'], ['Bent-over row', 3, '10-12', '60s'], ['Plank', 3, '40s', '30s'], ['Sepeda interval', 1, '15 mnt', '-']]),
  ],
  de: [
    B('Training A', 'Unterkörper', [['Kniebeuge mit Langhantel', 4, '8-10', '90s'], ['Beinpresse 45°', 4, '10-12', '90s'], ['Beinstrecker', 3, '12-15', '60s'], ['Rumänisches Kreuzheben mit Kurzhanteln', 3, '10-12', '60s'], ['Wadenheben stehend', 4, '15', '45s']]),
    B('Training B', 'Oberkörper', [['Bankdrücken mit Kurzhanteln', 4, '8-10', '90s'], ['Latzug', 4, '10-12', '90s'], ['Rudern am Kabel sitzend', 3, '10-12', '60s'], ['Seitheben', 3, '12-15', '45s'], ['Trizepsdrücken am Kabel', 3, '12-15', '45s']]),
    B('Training C', 'Ganzkörper + Cardio', [['Rumänisches Kreuzheben', 4, '8-10', '90s'], ['Ausfallschritte mit Kurzhanteln', 3, '10 je Bein', '60s'], ['Vorgebeugtes Rudern', 3, '10-12', '60s'], ['Unterarmstütz', 3, '40s', '30s'], ['Rad-Intervalle', 1, '15 Min.', '-']]),
  ],
};

const LESAO = { hi: 'दाएँ कंधे में टेंडिनाइटिस', ar: 'التهاب أوتار الكتف الأيمن', fr: "Tendinite à l'épaule droite", bn: 'ডান কাঁধে টেন্ডিনাইটিস', ru: 'Тендинит правого плеча', id: 'Tendinitis bahu kanan', de: 'Sehnenentzündung in der rechten Schulter' };

const RASCUNHO = {
  hi: { obs: 'दाएँ कंधे की वजह से सिर के ऊपर वाली एक्सरसाइज़ और बेंच प्रेस नहीं रखे।', ficha: [
    B('वर्कआउट A', 'निचला शरीर', [['बारबेल स्क्वाट', 4, '8-10', '90s'], ['45° लेग प्रेस', 4, '10-12', '90s'], ['लेग कर्ल', 3, '12', '60s'], ['हिप थ्रस्ट', 3, '10-12', '60s'], ['मशीन काफ़ रेज़', 4, '15', '45s']]),
    B('वर्कआउट B', 'पीठ और बाँहें', [['वाइड-ग्रिप लैट पुलडाउन', 4, '10-12', '90s'], ['सीटेड केबल रो', 3, '10-12', '60s'], ['फ़ेस पुल', 3, '12-15', '45s'], ['बारबेल कर्ल', 3, '10-12', '45s'], ['रोप ट्राइसेप्स पुशडाउन', 3, '12-15', '45s']]),
    B('वर्कआउट C', 'पूरा शरीर + कार्डियो', [['रोमानियन डेडलिफ़्ट', 4, '8-10', '90s'], ['डंबल लंज', 3, '10', '60s'], ['बारबेल बेंट-ओवर रो', 3, '10-12', '60s'], ['प्लैंक', 3, '40s', '30s'], ['स्टेशनरी बाइक', 1, '15 मि.', '-']])] },
  ar: { obs: 'بدون تمارين فوق الرأس أو ضغط بنش بسبب الكتف الأيمن.', ficha: [
    B('التمرين A', 'الجزء السفلي', [['سكوات بالبار', 4, '8-10', '90s'], ['مكبس الساقين 45°', 4, '10-12', '90s'], ['ثني الساقين', 3, '12', '60s'], ['دفع الورك', 3, '10-12', '60s'], ['رفع السمانة بالجهاز', 4, '15', '45s']]),
    B('التمرين B', 'الظهر والذراعان', [['سحب أمامي بقبضة واسعة', 4, '10-12', '90s'], ['تجديف بالكابل جلوسًا', 3, '10-12', '60s'], ['سحب للوجه', 3, '12-15', '45s'], ['ثني بالبار', 3, '10-12', '45s'], ['دفع الترايسبس بالحبل', 3, '12-15', '45s']]),
    B('التمرين C', 'الجسم كاملًا + كارديو', [['رفعة رومانية', 4, '8-10', '90s'], ['طعن بالدمبل', 3, '10', '60s'], ['تجديف منحنٍ بالبار', 3, '10-12', '60s'], ['بلانك', 3, '40s', '30s'], ['دراجة ثابتة', 1, '15 د', '-']])] },
  fr: { obs: "Pas d'exercices au-dessus de la tête ni de développé couché, à cause de l'épaule droite.", ficha: [
    B('Séance A', 'Bas du corps', [['Squat barre', 4, '8-10', '90s'], ['Presse à cuisses 45°', 4, '10-12', '90s'], ['Leg curl', 3, '12', '60s'], ['Hip thrust', 3, '10-12', '60s'], ['Mollets debout à la machine', 4, '15', '45s']]),
    B('Séance B', 'Dos et bras', [['Tirage vertical prise large', 4, '10-12', '90s'], ['Rowing assis à la poulie', 3, '10-12', '60s'], ['Face pull', 3, '12-15', '45s'], ['Curl barre', 3, '10-12', '45s'], ['Extension triceps à la corde', 3, '12-15', '45s']]),
    B('Séance C', 'Corps entier + cardio', [['Soulevé de terre roumain', 4, '8-10', '90s'], ['Fentes haltères', 3, '10', '60s'], ['Rowing barre buste penché', 3, '10-12', '60s'], ['Gainage', 3, '40s', '30s'], ["Vélo d'appartement", 1, '15 min', '-']])] },
  bn: { obs: 'ডান কাঁধের কারণে মাথার ওপরের ব্যায়াম ও বেঞ্চ প্রেস রাখা হয়নি।', ficha: [
    B('ওয়ার্কআউট A', 'নিচের শরীর', [['বারবেল স্কোয়াট', 4, '8-10', '90s'], ['45° লেগ প্রেস', 4, '10-12', '90s'], ['লেগ কার্ল', 3, '12', '60s'], ['হিপ থ্রাস্ট', 3, '10-12', '60s'], ['মেশিন কাফ রেইজ', 4, '15', '45s']]),
    B('ওয়ার্কআউট B', 'পিঠ ও বাহু', [['ওয়াইড-গ্রিপ ল্যাট পুলডাউন', 4, '10-12', '90s'], ['সিটেড কেবল রো', 3, '10-12', '60s'], ['ফেস পুল', 3, '12-15', '45s'], ['বারবেল কার্ল', 3, '10-12', '45s'], ['রোপ ট্রাইসেপস পুশডাউন', 3, '12-15', '45s']]),
    B('ওয়ার্কআউট C', 'পুরো শরীর + কার্ডিও', [['রোমানিয়ান ডেডলিফট', 4, '8-10', '90s'], ['ডাম্বেল লাঞ্জ', 3, '10', '60s'], ['বারবেল বেন্ট-ওভার রো', 3, '10-12', '60s'], ['প্ল্যাঙ্ক', 3, '40s', '30s'], ['স্টেশনারি বাইক', 1, '15 মি.', '-']])] },
  ru: { obs: 'Без упражнений над головой и жима лёжа из-за правого плеча.', ficha: [
    B('Тренировка A', 'Низ тела', [['Приседания со штангой', 4, '8-10', '90s'], ['Жим ногами 45°', 4, '10-12', '90s'], ['Сгибание ног', 3, '12', '60s'], ['Ягодичный мост', 3, '10-12', '60s'], ['Подъём на носки в тренажёре', 4, '15', '45s']]),
    B('Тренировка B', 'Спина и руки', [['Тяга верхнего блока широким хватом', 4, '10-12', '90s'], ['Тяга нижнего блока', 3, '10-12', '60s'], ['Тяга к лицу', 3, '12-15', '45s'], ['Подъём штанги на бицепс', 3, '10-12', '45s'], ['Разгибание с канатом', 3, '12-15', '45s']]),
    B('Тренировка C', 'Всё тело + кардио', [['Румынская тяга', 4, '8-10', '90s'], ['Выпады с гантелями', 3, '10', '60s'], ['Тяга штанги в наклоне', 3, '10-12', '60s'], ['Планка', 3, '40s', '30s'], ['Велотренажёр', 1, '15 мин', '-']])] },
  id: { obs: 'Tanpa gerakan di atas kepala dan bench press, karena bahu kanan.', ficha: [
    B('Latihan A', 'Tubuh bawah', [['Squat barbel', 4, '8-10', '90s'], ['Leg press 45°', 4, '10-12', '90s'], ['Leg curl', 3, '12', '60s'], ['Hip thrust', 3, '10-12', '60s'], ['Calf raise mesin', 4, '15', '45s']]),
    B('Latihan B', 'Punggung dan lengan', [['Lat pulldown grip lebar', 4, '10-12', '90s'], ['Seated cable row', 3, '10-12', '60s'], ['Face pull', 3, '12-15', '45s'], ['Barbell curl', 3, '10-12', '45s'], ['Rope triceps pushdown', 3, '12-15', '45s']]),
    B('Latihan C', 'Seluruh tubuh + kardio', [['Romanian deadlift', 4, '8-10', '90s'], ['Lunge dumbel', 3, '10', '60s'], ['Bent-over row barbel', 3, '10-12', '60s'], ['Plank', 3, '40s', '30s'], ['Sepeda statis', 1, '15 mnt', '-']])] },
  de: { obs: 'Keine Überkopfübungen und kein Bankdrücken wegen der rechten Schulter.', ficha: [
    B('Training A', 'Unterkörper', [['Kniebeuge mit Langhantel', 4, '8-10', '90s'], ['Beinpresse 45°', 4, '10-12', '90s'], ['Beinbeuger', 3, '12', '60s'], ['Hip Thrust', 3, '10-12', '60s'], ['Wadenheben an der Maschine', 4, '15', '45s']]),
    B('Training B', 'Rücken und Arme', [['Latzug breit', 4, '10-12', '90s'], ['Rudern am Kabel sitzend', 3, '10-12', '60s'], ['Face Pull', 3, '12-15', '45s'], ['Langhantel-Curl', 3, '10-12', '45s'], ['Trizepsdrücken am Seil', 3, '12-15', '45s']]),
    B('Training C', 'Ganzkörper + Cardio', [['Rumänisches Kreuzheben', 4, '8-10', '90s'], ['Ausfallschritte mit Kurzhanteln', 3, '10', '60s'], ['Langhantelrudern vorgebeugt', 3, '10-12', '60s'], ['Unterarmstütz', 3, '40s', '30s'], ['Ergometer', 1, '15 Min.', '-']])] },
};

// mensagem de acesso do vídeo do painel e busca do vídeo da dieta
const MSG_ACESSO = {
  hi: (n, link, cod) => `नमस्ते ${n}! आपका वर्कआउट और डाइट ऐप में तैयार है।\n\nलॉग इन के लिए टैप करें: ${link}\n\nअगर पूछा जाए, तो आपका एक्सेस कोड ${cod} है`,
  ar: (n, link, cod) => `مرحبًا ${n}! تمارينك ونظامك الغذائي جاهزان في التطبيق.\n\nاضغط للدخول: ${link}\n\nإذا طُلب منك، رمز دخولك هو ${cod}`,
  fr: (n, link, cod) => `Bonjour ${n} ! Votre entraînement et votre plan alimentaire sont dans l'appli.\n\nTouchez pour vous connecter : ${link}\n\nSi on vous le demande, votre code d'accès est ${cod}`,
  bn: (n, link, cod) => `হ্যালো ${n}! আপনার ওয়ার্কআউট ও ডায়েট অ্যাপে তৈরি।\n\nলগ ইন করতে ট্যাপ করুন: ${link}\n\nজিজ্ঞেস করলে, আপনার অ্যাক্সেস কোড ${cod}`,
  ru: (n, link, cod) => `Привет, ${n}! Твои тренировки и питание уже в приложении.\n\nНажми, чтобы войти: ${link}\n\nЕсли попросят, код доступа: ${cod}`,
  id: (n, link, cod) => `Halo ${n}! Latihan dan dietmu sudah ada di aplikasi.\n\nKetuk untuk masuk: ${link}\n\nJika diminta, kode aksesmu ${cod}`,
  de: (n, link, cod) => `Hallo ${n}! Dein Training und deine Ernährung sind in der App.\n\nZum Anmelden tippen: ${link}\n\nFalls gefragt, dein Zugangscode ist ${cod}`,
};
const BUSCA = { hi: 'चिकन', ar: 'دجاج', fr: 'poulet', bn: 'চিকেন', ru: 'куриная', id: 'ayam', de: 'hähnchen' };
// termos de intolerância à lactose nos nomes dos alimentos (ver comum.js)
const TERMOS_LACTOSE = { hi: ['दही', 'पनीर', 'दूध'], ar: ['زبادي', 'جبن', 'حليب'], fr: ['yaourt', 'fromage', 'lait'], bn: ['দই', 'পনির', 'দুধ'], ru: ['йогурт', 'сыр', 'молок'], id: ['yogurt', 'keju', 'susu'], de: ['joghurt', 'käse', 'milch'] };
const LOCALE = { hi: 'hi-IN', ar: 'ar', fr: 'fr-FR', bn: 'bn-BD', ru: 'ru-RU', id: 'id-ID', de: 'de-DE' };

module.exports = { IDIOMAS: Object.keys(PRO), PRO, ALUNOS, TEXTOS, ALIMENTOS, REFEICOES, FICHA, LESAO, RASCUNHO, MSG_ACESSO, BUSCA, TERMOS_LACTOSE, LOCALE };
