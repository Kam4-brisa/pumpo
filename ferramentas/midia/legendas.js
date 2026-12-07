// Textos dos vídeos nos 12 idiomas (os 7 mais novos em legendas_novos.js). *palavra* sai em destaque (verde da marca).
// Linhas quebradas à mão para caber na coluna da legenda. Vocabulário igual ao do site em cada idioma.
const T = {
  final: {
    pt: { titulo: 'Grátis para até *5 alunos.*', sub: ['Sem cartão de crédito', 'Pronto em 2 minutos'], botao: 'Começar grátis' },
    en: { titulo: 'Free for up to *5 clients.*', sub: ['No credit card', 'Ready in 2 minutes'], botao: 'Start for free' },
    es: { titulo: 'Gratis hasta *5 alumnos.*', sub: ['Sin tarjeta de crédito', 'Listo en 2 minutos'], botao: 'Empezar gratis' },
    zh: { titulo: '最多 *5 名学员*免费。', sub: ['无需信用卡', '2 分钟即可开始'], botao: '免费开始' },
    ja: { titulo: 'クライアント*5人まで*無料。', sub: ['クレジットカード不要', '2分で準備完了'], botao: '無料で始める' },
  },

  painel: {
    gancho: { pt: ['Qual aluno', '*parou de treinar?*'], en: ['Which client', '*stopped training?*'], es: ['¿Qué alumno', '*dejó de entrenar?*'], zh: ['哪个学员', '*停练了？*'], ja: ['来なくなった', '*クライアントは誰？*'] },
    atencao: {
      pt: { kicker: 'Precisa de atenção', linhas: ['O Pumpo avisa', '*antes* de você', 'perder o aluno.'], sub: 'Quem parou, quem sentiu dor e quem não pagou aparecem primeiro.' },
      en: { kicker: 'Needs attention', linhas: ['Pumpo warns you', '*before* you', 'lose a client.'], sub: "Who stopped, who felt pain and who hasn't paid show up first." },
      es: { kicker: 'Necesita atención', linhas: ['Pumpo te avisa', '*antes* de perder', 'al alumno.'], sub: 'Quién paró, quién sintió dolor y quién no pagó aparecen primero.' },
      zh: { kicker: '需要关注', linhas: ['在你失去学员', '*之前*，', 'Pumpo 先提醒你。'], sub: '谁停练了、谁受伤了、谁没付费，一眼就能看到。' },
      ja: { kicker: '要注意', linhas: ['クライアントを', '失う*前に*', 'Pumpoがお知らせ。'], sub: '来なくなった人、痛みを報告した人、未払いの人が最初に表示されます。' },
    },
    card: {
      pt: { kicker: 'Cada aluno', linhas: ['A evolução', 'de cada um,', '*sem abrir nada.*'], sub: 'Último treino, treinos da semana e curva de peso no card.' },
      en: { kicker: 'Every client', linhas: ["Everyone's", 'progress,', '*at a glance.*'], sub: 'Last workout, workouts this week and weight trend on the card.' },
      es: { kicker: 'Cada alumno', linhas: ['La evolución', 'de cada uno,', '*sin abrir nada.*'], sub: 'Último entreno, entrenos de la semana y curva de peso en la tarjeta.' },
      zh: { kicker: '每位学员', linhas: ['每个人的进展，', '*一眼看清。*'], sub: '最近训练、本周训练次数和体重曲线都在卡片上。' },
      ja: { kicker: 'クライアントごとに', linhas: ['全員の進捗が', '*ひと目でわかる。*'], sub: '最後のトレーニング、今週の回数、体重の推移をカードに表示。' },
    },
    enviar: {
      pt: { kicker: 'Enviar app', linhas: ['Um toque e', 'o plano está', '*no celular do aluno.*'], sub: 'Link e código pelo WhatsApp. Sem instalar nada.' },
      en: { kicker: 'Send app', linhas: ['One tap and', 'the plan is on', "*your client's phone.*"], sub: 'Link and code via WhatsApp. Nothing to install.' },
      es: { kicker: 'Enviar app', linhas: ['Un toque y', 'el plan está', '*en el celular del alumno.*'], sub: 'Enlace y código por WhatsApp. Sin instalar nada.' },
      zh: { kicker: '发送 App', linhas: ['一键发送，', '计划就在', '*学员手机上。*'], sub: '通过 WhatsApp 发送链接和代码，无需安装。' },
      ja: { kicker: 'アプリを送る', linhas: ['ワンタップで', 'プランが', '*クライアントのスマホに。*'], sub: 'リンクとコードをWhatsAppで。インストール不要。' },
    },
    whatsapp: { pt: 'WhatsApp', en: 'WhatsApp', es: 'WhatsApp', zh: 'WhatsApp', ja: 'WhatsApp' },
  },

  dieta: {
    gancho: { pt: ['Ainda somando macros', '*na calculadora?*'], en: ['Still adding up macros', '*on a calculator?*'], es: ['¿Todavía sumas macros', '*con calculadora?*'], zh: ['还在用计算器', '*算营养素？*'], ja: ['まだPFCを', '*電卓で計算してる？*'] },
    busca: {
      pt: { kicker: 'Dieta', linhas: ['Escolha o alimento.', '*As contas fecham*', '*sozinhas.*'], sub: 'Calorias, proteína, carbo, gordura e água somam enquanto você digita.' },
      en: { kicker: 'Diet', linhas: ['Pick the food.', '*The math*', '*does itself.*'], sub: 'Calories, protein, carbs, fat and water add up as you type.' },
      es: { kicker: 'Dieta', linhas: ['Elige el alimento.', '*Las cuentas*', '*se hacen solas.*'], sub: 'Calorías, proteína, carbos, grasa y agua se suman mientras escribes.' },
      zh: { kicker: '饮食', linhas: ['选好食物，', '*自动算好。*'], sub: '热量、蛋白质、碳水、脂肪和饮水量随输入实时汇总。' },
      ja: { kicker: '食事', linhas: ['食品を選ぶだけ。', '*計算は自動。*'], sub: 'カロリー、たんぱく質、炭水化物、脂質、水分を入力と同時に合計。' },
    },
    medidas: {
      pt: { kicker: 'Medidas caseiras', linhas: ['Em medidas', 'que o aluno', '*entende.*'], sub: 'Unidade, fatia, concha e filé, com os gramas ao lado.' },
      en: { kicker: 'Household measures', linhas: ['In measures', 'your client', '*understands.*'], sub: 'Units, slices, ladles and fillets, with the grams alongside.' },
      es: { kicker: 'Medidas caseras', linhas: ['En medidas', 'que el alumno', '*entiende.*'], sub: 'Unidad, rebanada, cucharón y filete, con los gramos al lado.' },
      zh: { kicker: '家常计量', linhas: ['用学员', '*看得懂的*', '计量单位。'], sub: '个、片、勺、块，旁边标注克数。' },
      ja: { kicker: '家庭の目安量', linhas: ['クライアントに', '*わかる単位で。*'], sub: '個、枚、お玉、切れ。グラムも併記。' },
    },
    anamnese: {
      pt: { kicker: 'Anamnese', linhas: ['Intolerância', 'na anamnese?', '*O editor avisa.*'], sub: 'O alimento que conflita fica marcado antes de você enviar.' },
      en: { kicker: 'Health intake', linhas: ['Intolerance on', 'the intake form?', '*The editor flags it.*'], sub: 'Conflicting foods are marked before you send.' },
      es: { kicker: 'Anamnesis', linhas: ['¿Intolerancia', 'en la anamnesis?', '*El editor avisa.*'], sub: 'El alimento en conflicto queda marcado antes de enviar.' },
      zh: { kicker: '健康问卷', linhas: ['问卷里有不耐受？', '*编辑器会提醒。*'], sub: '发送前，冲突的食物会被标出。' },
      ja: { kicker: '問診票', linhas: ['問診票に不耐症？', '*エディターが警告。*'], sub: '送信前に、合わない食品に印が付きます。' },
    },
    app: {
      pt: { kicker: 'App do aluno', linhas: ['Salvou,', '*já está no app.*', 'Com lista de compras.'], sub: 'O aluno vê as refeições do dia e a lista da semana no celular.' },
      en: { kicker: 'Client app', linhas: ['Save it and', "*it's in the app.*", 'Shopping list included.'], sub: "Your client sees today's meals and the week's list on their phone." },
      es: { kicker: 'App del alumno', linhas: ['Guardaste y', '*ya está en la app.*', 'Con lista de compras.'], sub: 'El alumno ve las comidas del día y la lista de la semana en el celular.' },
      zh: { kicker: '学员 App', linhas: ['保存后，', '*立即出现在 App。*', '还附带购物清单。'], sub: '学员在手机上查看当天餐食和一周清单。' },
      ja: { kicker: 'クライアントアプリ', linhas: ['保存すれば', '*すぐアプリに。*', '買い物リスト付き。'], sub: '今日の食事と1週間分のリストをスマホで確認。' },
    },
  },

  avaliacao: {
    gancho: { pt: ['Pollock', '*sem calculadora.*'], en: ['Skinfold math', '*without a calculator.*'], es: ['Pollock', '*sin calculadora.*'], zh: ['皮褶计算，', '*不用计算器。*'], ja: ['皮下脂肪の計算、', '*電卓なしで。*'] },
    dobras: {
      pt: { kicker: 'Avaliação física', linhas: ['Digite as dobras.', '*O % de gordura*', '*sai na hora.*'], sub: 'Protocolo de Pollock, com peso, idade e sexo preenchidos uma vez só.' },
      en: { kicker: 'Assessment', linhas: ['Type the skinfolds.', '*Body fat %*', '*comes out instantly.*'], sub: 'Pollock protocol, with weight, age and sex filled in only once.' },
      es: { kicker: 'Evaluación física', linhas: ['Escribe los pliegues.', '*El % de grasa*', '*sale al instante.*'], sub: 'Protocolo de Pollock, con peso, edad y sexo completados una sola vez.' },
      zh: { kicker: '体测', linhas: ['输入皮褶厚度，', '*体脂率立刻算出。*'], sub: 'Pollock 公式，体重、年龄和性别只需填写一次。' },
      ja: { kicker: '体力測定', linhas: ['皮下脂肪厚を入力。', '*体脂肪率がすぐ出る。*'], sub: 'Pollock法。体重・年齢・性別は一度入力するだけ。' },
    },
    outras: {
      pt: { kicker: '8 calculadoras', linhas: ['Calorias, VO₂', 'e zonas de treino', '*no mesmo lugar.*'], sub: 'TMB, IMC, 1RM, cintura e proteína também.' },
      en: { kicker: '8 calculators', linhas: ['Calories, VO₂', 'and training zones', '*in one place.*'], sub: 'BMR, BMI, 1RM, waist and protein too.' },
      es: { kicker: '8 calculadoras', linhas: ['Calorías, VO₂', 'y zonas de entreno', '*en un solo lugar.*'], sub: 'TMB, IMC, 1RM, cintura y proteína también.' },
      zh: { kicker: '8 个计算器', linhas: ['热量、最大摄氧量', '和心率区间，', '*都在一处。*'], sub: '还有基础代谢、BMI、1RM、腰围和蛋白质。' },
      ja: { kicker: '8つの計算機', linhas: ['カロリー、VO₂、', '心拍ゾーンが', '*ひとつの画面に。*'], sub: '基礎代謝、BMI、1RM、ウエスト、たんぱく質も。' },
    },
    evolucao: {
      pt: { kicker: 'Evolução', linhas: ['Cada avaliação', 'vira um ponto', '*no gráfico.*'], sub: 'Peso, gordura e medidas lado a lado, com o histórico do aluno.' },
      en: { kicker: 'Progress', linhas: ['Every assessment', 'becomes a point', '*on the chart.*'], sub: 'Weight, body fat and measurements side by side, with the full history.' },
      es: { kicker: 'Evolución', linhas: ['Cada evaluación', 'es un punto', '*en el gráfico.*'], sub: 'Peso, grasa y medidas lado a lado, con el historial del alumno.' },
      zh: { kicker: '进展', linhas: ['每次体测', '*都记录在曲线上。*'], sub: '体重、体脂和围度并排显示，附完整历史。' },
      ja: { kicker: '進捗', linhas: ['測定するたびに', '*グラフに記録。*'], sub: '体重・体脂肪・サイズを並べて、履歴もすべて。' },
    },
  },

  ia: {
    gancho: { pt: ['Ficha nova', '*sem começar do zero.*'], en: ['A new program', '*without starting from scratch.*'], es: ['Rutina nueva', '*sin empezar de cero.*'], zh: ['新训练计划，', '*不用从零开始。*'], ja: ['新しいメニューを', '*ゼロから作らない。*'] },
    modal: {
      pt: { kicker: 'Gerar com IA', linhas: ['A IA lê', '*a anamnese*', 'do aluno.'], sub: 'Objetivo, nível, dias e restrições já vêm preenchidos.' },
      en: { kicker: 'Generate with AI', linhas: ['The AI reads', "*your client's*", '*intake form.*'], sub: 'Goal, level, days and restrictions come pre-filled.' },
      es: { kicker: 'Generar con IA', linhas: ['La IA lee', '*la anamnesis*', 'del alumno.'], sub: 'Objetivo, nivel, días y restricciones ya vienen completados.' },
      zh: { kicker: 'AI 生成', linhas: ['AI 会读取', '*学员的健康问卷。*'], sub: '目标、水平、天数和限制已自动填好。' },
      ja: { kicker: 'AIで作成', linhas: ['AIが', '*問診票を読み取る。*'], sub: '目標・レベル・日数・制限は自動入力。' },
    },
    vivo: {
      pt: { kicker: 'Ao vivo', linhas: ['E monta', 'o rascunho', '*na sua frente.*'], sub: 'Treino por treino, com os exercícios do catálogo.' },
      en: { kicker: 'Live', linhas: ['And builds', 'the draft', '*right in front of you.*'], sub: 'Workout by workout, from the exercise catalog.' },
      es: { kicker: 'En vivo', linhas: ['Y arma', 'el borrador', '*delante de ti.*'], sub: 'Entreno por entreno, con los ejercicios del catálogo.' },
      zh: { kicker: '实时生成', linhas: ['草稿', '*当场生成。*'], sub: '逐个训练日生成，使用动作库里的动作。' },
      ja: { kicker: 'ライブ', linhas: ['下書きが', '*目の前でできあがる。*'], sub: 'トレーニングごとに、種目カタログから作成。' },
    },
    revisao: {
      pt: { kicker: 'Você decide', linhas: ['Você revisa,', 'ajusta', '*e envia.*'], sub: 'Nada vai para o aluno sem passar por você.' },
      en: { kicker: 'You decide', linhas: ['You review,', 'tweak', '*and send.*'], sub: 'Nothing reaches your client without you.' },
      es: { kicker: 'Tú decides', linhas: ['Revisas,', 'ajustas', '*y envías.*'], sub: 'Nada llega al alumno sin pasar por ti.' },
      zh: { kicker: '你来决定', linhas: ['你来检查、', '调整，', '*再发送。*'], sub: '未经你确认，不会发给学员。' },
      ja: { kicker: '決めるのはあなた', linhas: ['確認して、', '調整して、', '*送信。*'], sub: 'あなたの確認なしにクライアントへは届きません。' },
    },
    chat: {
      pt: { kicker: 'Nutri Virtual', linhas: ['E responde', 'o aluno enquanto', '*você descansa.*'], sub: 'Dúvidas de dieta e treino, a qualquer hora.' },
      en: { kicker: 'Virtual Nutritionist', linhas: ['And answers', 'your client', '*while you rest.*'], sub: 'Diet and workout questions, any time.' },
      es: { kicker: 'Nutri Virtual', linhas: ['Y responde', 'al alumno mientras', '*descansas.*'], sub: 'Dudas de dieta y entreno, a cualquier hora.' },
      zh: { kicker: '虚拟营养师', linhas: ['你休息时，', '*它替你回复学员。*'], sub: '饮食和训练问题，随时解答。' },
      ja: { kicker: 'Nutri Virtual', linhas: ['休んでいる間も', '*クライアントに回答。*'], sub: '食事とトレーニングの質問に、いつでも。' },
    },
    // resposta de exemplo do Nutri Virtual (sem chave de IA na gravação)
    resposta: {
      pt: 'Pode sim! Troque os 120 g de arroz integral por 150 g de batata-doce cozida. Os carboidratos ficam parecidos e a proteína continua vindo do frango.',
      en: 'Sure! Swap the 120 g of brown rice for 150 g of cooked sweet potato. Carbs stay about the same and your protein still comes from the chicken.',
      es: '¡Claro! Cambia los 120 g de arroz integral por 150 g de boniato cocido. Los carbohidratos quedan parecidos y la proteína sigue viniendo del pollo.',
      zh: '可以！把 120 克糙米饭换成 150 克煮红薯。碳水化合物差不多，蛋白质依然来自鸡胸肉。',
      ja: '大丈夫です！玄米ごはん120gを、ゆでたさつまいも150gに替えましょう。炭水化物はほぼ同じで、たんぱく質は鶏むね肉からとれます。',
    },
  },
};

// hi, ar, fr, bn, ru, id, de: legendas_novos.js tem a mesma estrutura; cada folha por idioma ganha os idiomas novos
const IDIOMAS = ['pt', 'en', 'es', 'zh', 'ja', 'hi', 'ar', 'fr', 'bn', 'ru', 'id', 'de'];
(function juntar(base, novos) {
  for (const [k, v] of Object.entries(novos)) {
    if (v && typeof v === 'object' && !Array.isArray(v) && Object.keys(v).every(l => IDIOMAS.includes(l))) Object.assign(base[k], v);
    else juntar(base[k], v);
  }
})(T, require('./legendas_novos'));

// L(lang).painel.atencao -> { kicker, linhas, sub } no idioma
module.exports = lang => {
  const pega = o => (o && typeof o === 'object' && !Array.isArray(o) && o[lang] !== undefined && (lang in o) && Object.keys(o).every(k => IDIOMAS.includes(k))) ? o[lang]
    : (o && typeof o === 'object' && !Array.isArray(o)) ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k, pega(v)])) : o;
  return pega(T);
};
