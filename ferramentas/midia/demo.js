// Conta de demonstração usada nos vídeos e prints: o mesmo roteiro nos 12 idiomas (os 7 mais novos em demo_novos.js), com nomes e textos de cada país.
// Os alimentos ficam com o nome da TACO no banco (pt); nos outros idiomas a gravação troca o nome pelo da coluna do idioma
// (ver comum.js > aliasAlimentos). Nada aqui é depoimento ou número de cliente real: é a conta de exemplo.

const IDIOMAS = ['pt', 'en', 'es', 'zh', 'ja'];

// Profissional dono da conta
const PRO = {
  pt: 'Rafael Costa', en: 'Ryan Mitchell', es: 'Javier Ortega', zh: '李伟', ja: '佐藤 健',
};

// [nome, objetivo, peso inicial, sexo]. O primeiro é a aluna que aparece em destaque.
// papel: parado (sem treinar há 7+ dias), dor (relatou dor), feedback (mandou mensagem não lida)
const ALUNOS = {
  pt: [
    ['Marina Lopes', 'Emagrecimento', 72.4, 'F'], ['Rafael Souza', 'Hipertrofia', 78.0, 'M'], ['Ana Paula Reis', 'Emagrecimento', 69.8, 'F'],
    ['Bruno Carvalho', 'Hipertrofia', 84.1, 'M'], ['Camila Torres', 'Condicionamento', 61.5, 'F'], ['Diego Martins', 'Força', 90.3, 'M'],
    ['Fernanda Alves', 'Definição', 58.9, 'F'], ['Gustavo Lima', 'Emagrecimento', 96.2, 'M'], ['Juliana Rocha', 'Saúde', 64.0, 'F'],
    ['Lucas Pereira', 'Hipertrofia', 71.7, 'M'], ['Patrícia Gomes', 'Emagrecimento', 80.5, 'F'], ['Thiago Ribeiro', 'Corrida', 74.2, 'M'],
    ['Beatriz Nunes', 'Definição', 56.3, 'F'], ['Eduardo Santos', 'Saúde', 88.0, 'M'],
  ],
  en: [
    ['Emily Parker', 'Fat loss', 72.4, 'F'], ['Jake Turner', 'Muscle gain', 78.0, 'M'], ['Olivia Reed', 'Fat loss', 69.8, 'F'],
    ['Brian Carter', 'Muscle gain', 84.1, 'M'], ['Chloe Bennett', 'Conditioning', 61.5, 'F'], ['David Morgan', 'Strength', 90.3, 'M'],
    ['Grace Scott', 'Toning', 58.9, 'F'], ['Henry Adams', 'Fat loss', 96.2, 'M'], ['Isabel Ford', 'Health', 64.0, 'F'],
    ['Lucas Allen', 'Muscle gain', 71.7, 'M'], ['Megan Price', 'Fat loss', 80.5, 'F'], ['Nathan Brooks', 'Running', 74.2, 'M'],
    ['Sophie Hall', 'Toning', 56.3, 'F'], ['Ethan Cole', 'Health', 88.0, 'M'],
  ],
  es: [
    ['Lucía Romero', 'Pérdida de grasa', 72.4, 'F'], ['Pablo Navarro', 'Hipertrofia', 78.0, 'M'], ['Carmen Ruiz', 'Pérdida de grasa', 69.8, 'F'],
    ['Sergio Molina', 'Hipertrofia', 84.1, 'M'], ['Elena Castro', 'Acondicionamiento', 61.5, 'F'], ['Álvaro Ortiz', 'Fuerza', 90.3, 'M'],
    ['Marta Delgado', 'Definición', 58.9, 'F'], ['Raúl Herrera', 'Pérdida de grasa', 96.2, 'M'], ['Sara Morales', 'Salud', 64.0, 'F'],
    ['Daniel Vega', 'Hipertrofia', 71.7, 'M'], ['Paula Iglesias', 'Pérdida de grasa', 80.5, 'F'], ['Adrián Medina', 'Carrera', 74.2, 'M'],
    ['Nuria Serrano', 'Definición', 56.3, 'F'], ['Javier Blanco', 'Salud', 88.0, 'M'],
  ],
  zh: [
    ['王芳', '减脂', 72.4, 'F'], ['张磊', '增肌', 78.0, 'M'], ['刘婷', '减脂', 69.8, 'F'],
    ['陈浩', '增肌', 84.1, 'M'], ['杨雪', '体能', 61.5, 'F'], ['赵强', '力量', 90.3, 'M'],
    ['黄敏', '塑形', 58.9, 'F'], ['周杰', '减脂', 96.2, 'M'], ['吴静', '健康', 64.0, 'F'],
    ['徐明', '增肌', 71.7, 'M'], ['孙丽', '减脂', 80.5, 'F'], ['马超', '跑步', 74.2, 'M'],
    ['朱琳', '塑形', 56.3, 'F'], ['胡斌', '健康', 88.0, 'M'],
  ],
  ja: [
    ['山田 さくら', '減量', 72.4, 'F'], ['鈴木 翔', '筋肥大', 78.0, 'M'], ['高橋 美咲', '減量', 69.8, 'F'],
    ['田中 大輔', '筋肥大', 84.1, 'M'], ['伊藤 彩', '体力づくり', 61.5, 'F'], ['渡辺 剛', '筋力', 90.3, 'M'],
    ['中村 愛', '引き締め', 58.9, 'F'], ['小林 誠', '減量', 96.2, 'M'], ['加藤 由美', '健康', 64.0, 'F'],
    ['吉田 拓也', '筋肥大', 71.7, 'M'], ['山本 恵', '減量', 80.5, 'F'], ['松本 陸', 'ランニング', 74.2, 'M'],
    ['井上 真央', '引き締め', 56.3, 'F'], ['木村 健太', '健康', 88.0, 'M'],
  ],
};
// índices em ALUNOS
const PAPEIS = { destaque: 0, dor: 3, parados: [7, 10], feedback: [0, 1, 4], carga: [0, 1, 5] };

// Textos que o aluno manda (feedback do check-in, dor, diário)
const TEXTOS = {
  pt: {
    feedback: ['Semana ótima! Consegui seguir a dieta até no fim de semana.', 'Subi a carga no agachamento, senti bem.', 'Posso trocar o arroz do almoço por batata-doce?'],
    dor_local: 'Ombro direito', dor_obs: 'Doeu no desenvolvimento, na última série.',
    diario: ['Almoço fora: salada e frango grelhado', 'Lanche da tarde: iogurte com aveia', 'Jantar: omelete com legumes'],
  },
  en: {
    feedback: ['Great week! I stuck to the diet even on the weekend.', 'Went up on squats, felt strong.', 'Can I swap the rice at lunch for sweet potato?'],
    dor_local: 'Right shoulder', dor_obs: 'Hurt on the shoulder press, last set.',
    diario: ['Lunch out: salad and grilled chicken', 'Afternoon snack: yogurt with oats', 'Dinner: veggie omelette'],
  },
  es: {
    feedback: ['¡Semana genial! Seguí la dieta incluso el fin de semana.', 'Subí peso en la sentadilla, me sentí fuerte.', '¿Puedo cambiar el arroz del almuerzo por boniato?'],
    dor_local: 'Hombro derecho', dor_obs: 'Me dolió en el press militar, última serie.',
    diario: ['Almuerzo fuera: ensalada y pollo a la plancha', 'Merienda: yogur con avena', 'Cena: tortilla de verduras'],
  },
  zh: {
    feedback: ['这周很棒！周末也坚持了饮食计划。', '深蹲加重了，感觉很好。', '午餐的米饭可以换成红薯吗？'],
    dor_local: '右肩', dor_obs: '推举最后一组时疼。',
    diario: ['外出午餐：沙拉和烤鸡胸', '下午加餐：酸奶加燕麦', '晚餐：蔬菜煎蛋卷'],
  },
  ja: {
    feedback: ['最高の一週間！週末も食事プランを守れました。', 'スクワットの重量を上げました。調子いいです。', '昼のご飯をさつまいもに替えてもいいですか？'],
    dor_local: '右肩', dor_obs: 'ショルダープレスの最後のセットで痛みました。',
    diario: ['外食ランチ：サラダとグリルチキン', '午後の間食：ヨーグルトとオーツ', '夕食：野菜オムレツ'],
  },
};

// Alimentos da TACO usados na dieta de exemplo, com o nome que aparece em cada idioma
const ALIMENTOS = {
  'Ovo, de galinha, inteiro, cozido/10minutos': { en: 'Egg, whole, hard-boiled', es: 'Huevo entero, cocido', zh: '水煮蛋', ja: 'ゆで卵' },
  'Pão, trigo, forma, integral': { en: 'Whole wheat bread', es: 'Pan de molde integral', zh: '全麦面包', ja: '全粒粉食パン' },
  'Mamão, Papaia, cru': { en: 'Papaya, raw', es: 'Papaya, cruda', zh: '木瓜', ja: 'パパイヤ' },
  'Iogurte, natural, desnatado': { en: 'Plain yogurt, nonfat', es: 'Yogur natural desnatado', zh: '脱脂原味酸奶', ja: '無脂肪プレーンヨーグルト' },
  'Aveia, flocos, crua': { en: 'Rolled oats', es: 'Copos de avena', zh: '燕麦片', ja: 'オートミール' },
  'Banana, prata, crua': { en: 'Banana', es: 'Plátano', zh: '香蕉', ja: 'バナナ' },
  'Arroz, integral, cozido': { en: 'Brown rice, cooked', es: 'Arroz integral, cocido', zh: '糙米饭', ja: '玄米ごはん' },
  'Feijão, carioca, cozido': { en: 'Pinto beans, cooked', es: 'Frijoles pintos, cocidos', zh: '斑豆（煮）', ja: 'うずら豆（ゆで）' },
  'Frango, peito, sem pele, grelhado': { en: 'Chicken breast, grilled', es: 'Pechuga de pollo a la plancha', zh: '烤鸡胸肉', ja: '鶏むね肉（グリル）' },
  'Brócolis, cozido': { en: 'Broccoli, cooked', es: 'Brócoli, cocido', zh: '西兰花（煮）', ja: 'ブロッコリー（ゆで）' },
  'Azeite, de oliva, extra virgem': { en: 'Extra virgin olive oil', es: 'Aceite de oliva virgen extra', zh: '特级初榨橄榄油', ja: 'エキストラバージンオリーブオイル' },
  'Batata, doce, cozida': { en: 'Sweet potato, cooked', es: 'Boniato, cocido', zh: '红薯（煮）', ja: 'さつまいも（ゆで）' },
  'Carne, bovina, patinho, sem gordura, grelhado': { en: 'Lean beef, grilled', es: 'Ternera magra a la plancha', zh: '瘦牛肉（烤）', ja: '牛赤身肉（グリル）' },
  'Queijo, minas, frescal': { en: 'Fresh white cheese', es: 'Queso fresco', zh: '新鲜白奶酪', ja: 'フレッシュチーズ' },
  'Alface, crespa, crua': { en: 'Lettuce', es: 'Lechuga', zh: '生菜', ja: 'レタス' },
  'Tomate, com semente, cru': { en: 'Tomato', es: 'Tomate', zh: '番茄', ja: 'トマト' },
};

// Dieta da aluna em destaque (~1.600 kcal). [alimento TACO, quantidade, medida caseira ou '' para gramas]
const REFEICOES = [
  { titulo: { pt: 'Café da manhã', en: 'Breakfast', es: 'Desayuno', zh: '早餐', ja: '朝食' }, horario: '07:00', agua: 300, alimentos: [
    ['Ovo, de galinha, inteiro, cozido/10minutos', 2, 'unidade'], ['Pão, trigo, forma, integral', 2, 'fatia'], ['Mamão, Papaia, cru', 150, ''] ] },
  { titulo: { pt: 'Lanche da manhã', en: 'Morning snack', es: 'Media mañana', zh: '上午加餐', ja: '午前の間食' }, horario: '10:00', agua: 500, alimentos: [
    ['Iogurte, natural, desnatado', 170, ''], ['Aveia, flocos, crua', 30, ''] ] },
  { titulo: { pt: 'Almoço', en: 'Lunch', es: 'Almuerzo', zh: '午餐', ja: '昼食' }, horario: '12:30', agua: 500, alimentos: [
    ['Arroz, integral, cozido', 120, ''], ['Feijão, carioca, cozido', 1, 'concha'], ['Frango, peito, sem pele, grelhado', 1, 'filé'], ['Brócolis, cozido', 80, ''], ['Azeite, de oliva, extra virgem', 5, ''] ] },
  { titulo: { pt: 'Lanche da tarde', en: 'Afternoon snack', es: 'Merienda', zh: '下午加餐', ja: '午後の間食' }, horario: '16:00', agua: 500, alimentos: [
    ['Banana, prata, crua', 1, 'unidade'], ['Queijo, minas, frescal', 30, ''] ] },
  { titulo: { pt: 'Jantar', en: 'Dinner', es: 'Cena', zh: '晚餐', ja: '夕食' }, horario: '19:30', agua: 500, alimentos: [
    ['Batata, doce, cozida', 150, ''], ['Carne, bovina, patinho, sem gordura, grelhado', 120, ''], ['Alface, crespa, crua', 40, ''], ['Tomate, com semente, cru', 80, ''] ] },
];

// Ficha de treino (nomes de exercício são texto do profissional, então vão no idioma da conta)
const FICHA = {
  pt: [
    { titulo: 'Treino A', foco: 'Inferiores', exercicios: [['Agachamento livre', 4, '8-10', '90s'], ['Leg press 45°', 4, '10-12', '90s'], ['Cadeira extensora', 3, '12-15', '60s'], ['Stiff com halteres', 3, '10-12', '60s'], ['Panturrilha em pé', 4, '15', '45s']] },
    { titulo: 'Treino B', foco: 'Superiores', exercicios: [['Supino reto com halteres', 4, '8-10', '90s'], ['Puxada frontal', 4, '10-12', '90s'], ['Remada baixa', 3, '10-12', '60s'], ['Elevação lateral', 3, '12-15', '45s'], ['Tríceps na polia', 3, '12-15', '45s']] },
    { titulo: 'Treino C', foco: 'Corpo todo + cardio', exercicios: [['Levantamento terra romeno', 4, '8-10', '90s'], ['Afundo com halteres', 3, '10 cada', '60s'], ['Remada curvada', 3, '10-12', '60s'], ['Prancha', 3, '40s', '30s'], ['Bike (intervalado)', 1, '15 min', '-']] },
  ],
  en: [
    { titulo: 'Workout A', foco: 'Lower body', exercicios: [['Back squat', 4, '8-10', '90s'], ['45° leg press', 4, '10-12', '90s'], ['Leg extension', 3, '12-15', '60s'], ['Dumbbell RDL', 3, '10-12', '60s'], ['Standing calf raise', 4, '15', '45s']] },
    { titulo: 'Workout B', foco: 'Upper body', exercicios: [['Dumbbell bench press', 4, '8-10', '90s'], ['Lat pulldown', 4, '10-12', '90s'], ['Seated cable row', 3, '10-12', '60s'], ['Lateral raise', 3, '12-15', '45s'], ['Triceps pushdown', 3, '12-15', '45s']] },
    { titulo: 'Workout C', foco: 'Full body + cardio', exercicios: [['Romanian deadlift', 4, '8-10', '90s'], ['Dumbbell lunge', 3, '10 each', '60s'], ['Bent-over row', 3, '10-12', '60s'], ['Plank', 3, '40s', '30s'], ['Bike intervals', 1, '15 min', '-']] },
  ],
  es: [
    { titulo: 'Entreno A', foco: 'Tren inferior', exercicios: [['Sentadilla libre', 4, '8-10', '90s'], ['Prensa 45°', 4, '10-12', '90s'], ['Extensión de cuádriceps', 3, '12-15', '60s'], ['Peso muerto rumano con mancuernas', 3, '10-12', '60s'], ['Gemelos de pie', 4, '15', '45s']] },
    { titulo: 'Entreno B', foco: 'Tren superior', exercicios: [['Press de banca con mancuernas', 4, '8-10', '90s'], ['Jalón al pecho', 4, '10-12', '90s'], ['Remo sentado en polea', 3, '10-12', '60s'], ['Elevaciones laterales', 3, '12-15', '45s'], ['Tríceps en polea', 3, '12-15', '45s']] },
    { titulo: 'Entreno C', foco: 'Cuerpo completo + cardio', exercicios: [['Peso muerto rumano', 4, '8-10', '90s'], ['Zancadas con mancuernas', 3, '10 c/u', '60s'], ['Remo inclinado', 3, '10-12', '60s'], ['Plancha', 3, '40s', '30s'], ['Bici (intervalos)', 1, '15 min', '-']] },
  ],
  zh: [
    { titulo: '训练 A', foco: '下肢', exercicios: [['杠铃深蹲', 4, '8-10', '90s'], ['45° 腿举', 4, '10-12', '90s'], ['腿屈伸', 3, '12-15', '60s'], ['哑铃罗马尼亚硬拉', 3, '10-12', '60s'], ['站姿提踵', 4, '15', '45s']] },
    { titulo: '训练 B', foco: '上肢', exercicios: [['哑铃卧推', 4, '8-10', '90s'], ['高位下拉', 4, '10-12', '90s'], ['坐姿划船', 3, '10-12', '60s'], ['侧平举', 3, '12-15', '45s'], ['绳索下压', 3, '12-15', '45s']] },
    { titulo: '训练 C', foco: '全身 + 有氧', exercicios: [['罗马尼亚硬拉', 4, '8-10', '90s'], ['哑铃弓步', 3, '每侧10', '60s'], ['俯身划船', 3, '10-12', '60s'], ['平板支撑', 3, '40s', '30s'], ['单车间歇', 1, '15 分钟', '-']] },
  ],
  ja: [
    { titulo: 'トレーニングA', foco: '下半身', exercicios: [['バーベルスクワット', 4, '8-10', '90s'], ['45°レッグプレス', 4, '10-12', '90s'], ['レッグエクステンション', 3, '12-15', '60s'], ['ダンベルRDL', 3, '10-12', '60s'], ['スタンディングカーフレイズ', 4, '15', '45s']] },
    { titulo: 'トレーニングB', foco: '上半身', exercicios: [['ダンベルベンチプレス', 4, '8-10', '90s'], ['ラットプルダウン', 4, '10-12', '90s'], ['シーテッドロー', 3, '10-12', '60s'], ['サイドレイズ', 3, '12-15', '45s'], ['トライセプスプッシュダウン', 3, '12-15', '45s']] },
    { titulo: 'トレーニングC', foco: '全身 + 有酸素', exercicios: [['ルーマニアンデッドリフト', 4, '8-10', '90s'], ['ダンベルランジ', 3, '各10', '60s'], ['ベントオーバーロウ', 3, '10-12', '60s'], ['プランク', 3, '40s', '30s'], ['バイク インターバル', 1, '15分', '-']] },
  ],
};

// Lesão na anamnese da aluna em destaque: o rascunho da IA do vídeo evita exercícios que forçam o ombro
const LESAO = { pt: 'Tendinite no ombro direito', en: 'Right shoulder tendinitis', es: 'Tendinitis en el hombro derecho', zh: '右肩肌腱炎', ja: '右肩の腱炎' };

// Rascunho de ficha que a IA "devolve" no vídeo (sem chave de IA na gravação): 3 treinos, sem supino,
// desenvolvimento nem elevação lateral por causa do ombro. [nome, séries, reps, descanso]
const RASCUNHO = {
  pt: { obs: 'Sem exercícios acima da cabeça nem supino, por causa do ombro direito.', ficha: [
    { titulo: 'Treino A', foco: 'Inferiores', exercicios: [['Agachamento livre', 4, '8-10', '90s'], ['Leg press 45°', 4, '10-12', '90s'], ['Cadeira flexora', 3, '12', '60s'], ['Elevação pélvica (hip thrust)', 3, '10-12', '60s'], ['Panturrilha em pé na máquina', 4, '15', '45s']] },
    { titulo: 'Treino B', foco: 'Costas e braços', exercicios: [['Puxada frontal aberta', 4, '10-12', '90s'], ['Remada baixa sentada (triângulo)', 3, '10-12', '60s'], ['Face pull', 3, '12-15', '45s'], ['Rosca direta com barra', 3, '10-12', '45s'], ['Tríceps na polia com corda', 3, '12-15', '45s']] },
    { titulo: 'Treino C', foco: 'Corpo todo + cardio', exercicios: [['Levantamento terra romeno', 4, '8-10', '90s'], ['Afundo com halteres', 3, '10', '60s'], ['Remada curvada com barra', 3, '10-12', '60s'], ['Prancha frontal', 3, '40s', '30s'], ['Bicicleta ergométrica', 1, '15 min', '-']] } ] },
  en: { obs: 'No overhead work or bench press because of the right shoulder.', ficha: [
    { titulo: 'Workout A', foco: 'Lower body', exercicios: [['Back squat', 4, '8-10', '90s'], ['45° leg press', 4, '10-12', '90s'], ['Leg curl', 3, '12', '60s'], ['Hip thrust', 3, '10-12', '60s'], ['Standing calf raise', 4, '15', '45s']] },
    { titulo: 'Workout B', foco: 'Back and arms', exercicios: [['Wide-grip lat pulldown', 4, '10-12', '90s'], ['Seated cable row', 3, '10-12', '60s'], ['Face pull', 3, '12-15', '45s'], ['Barbell curl', 3, '10-12', '45s'], ['Rope triceps pushdown', 3, '12-15', '45s']] },
    { titulo: 'Workout C', foco: 'Full body + cardio', exercicios: [['Romanian deadlift', 4, '8-10', '90s'], ['Dumbbell lunge', 3, '10', '60s'], ['Barbell bent-over row', 3, '10-12', '60s'], ['Plank', 3, '40s', '30s'], ['Stationary bike', 1, '15 min', '-']] } ] },
  es: { obs: 'Sin ejercicios por encima de la cabeza ni press de banca, por el hombro derecho.', ficha: [
    { titulo: 'Entreno A', foco: 'Tren inferior', exercicios: [['Sentadilla libre', 4, '8-10', '90s'], ['Prensa 45°', 4, '10-12', '90s'], ['Curl femoral', 3, '12', '60s'], ['Hip thrust', 3, '10-12', '60s'], ['Gemelos de pie en máquina', 4, '15', '45s']] },
    { titulo: 'Entreno B', foco: 'Espalda y brazos', exercicios: [['Jalón al pecho abierto', 4, '10-12', '90s'], ['Remo sentado en polea', 3, '10-12', '60s'], ['Face pull', 3, '12-15', '45s'], ['Curl con barra', 3, '10-12', '45s'], ['Tríceps en polea con cuerda', 3, '12-15', '45s']] },
    { titulo: 'Entreno C', foco: 'Cuerpo completo + cardio', exercicios: [['Peso muerto rumano', 4, '8-10', '90s'], ['Zancadas con mancuernas', 3, '10', '60s'], ['Remo con barra', 3, '10-12', '60s'], ['Plancha frontal', 3, '40s', '30s'], ['Bicicleta estática', 1, '15 min', '-']] } ] },
  zh: { obs: '因右肩问题，不安排过头动作和卧推。', ficha: [
    { titulo: '训练 A', foco: '下肢', exercicios: [['杠铃深蹲', 4, '8-10', '90s'], ['45° 腿举', 4, '10-12', '90s'], ['腿弯举', 3, '12', '60s'], ['臀推', 3, '10-12', '60s'], ['器械站姿提踵', 4, '15', '45s']] },
    { titulo: '训练 B', foco: '背部和手臂', exercicios: [['宽握高位下拉', 4, '10-12', '90s'], ['坐姿绳索划船', 3, '10-12', '60s'], ['面拉', 3, '12-15', '45s'], ['杠铃弯举', 3, '10-12', '45s'], ['绳索下压', 3, '12-15', '45s']] },
    { titulo: '训练 C', foco: '全身 + 有氧', exercicios: [['罗马尼亚硬拉', 4, '8-10', '90s'], ['哑铃弓步', 3, '10', '60s'], ['杠铃俯身划船', 3, '10-12', '60s'], ['平板支撑', 3, '40s', '30s'], ['固定单车', 1, '15 分钟', '-']] } ] },
  ja: { obs: '右肩のため、頭上の種目とベンチプレスは入れていません。', ficha: [
    { titulo: 'トレーニングA', foco: '下半身', exercicios: [['バーベルスクワット', 4, '8-10', '90s'], ['45°レッグプレス', 4, '10-12', '90s'], ['レッグカール', 3, '12', '60s'], ['ヒップスラスト', 3, '10-12', '60s'], ['マシン・カーフレイズ', 4, '15', '45s']] },
    { titulo: 'トレーニングB', foco: '背中と腕', exercicios: [['ワイドグリップ・ラットプルダウン', 4, '10-12', '90s'], ['シーテッドケーブルロー', 3, '10-12', '60s'], ['フェイスプル', 3, '12-15', '45s'], ['バーベルカール', 3, '10-12', '45s'], ['ロープ・プッシュダウン', 3, '12-15', '45s']] },
    { titulo: 'トレーニングC', foco: '全身 + 有酸素', exercicios: [['ルーマニアンデッドリフト', 4, '8-10', '90s'], ['ダンベルランジ', 3, '10', '60s'], ['バーベル・ベントオーバーロウ', 3, '10-12', '60s'], ['プランク', 3, '40s', '30s'], ['エアロバイク', 1, '15分', '-']] } ] },
};

// hi, ar, fr, bn, ru, id, de
const N = require('./demo_novos');
IDIOMAS.push(...N.IDIOMAS);
for (const [obj, novos] of [[PRO, N.PRO], [ALUNOS, N.ALUNOS], [TEXTOS, N.TEXTOS], [FICHA, N.FICHA], [LESAO, N.LESAO], [RASCUNHO, N.RASCUNHO]]) Object.assign(obj, novos);
for (const [pt, nomes] of Object.entries(N.ALIMENTOS)) Object.assign(ALIMENTOS[pt], nomes);
REFEICOES.forEach((r, i) => Object.assign(r.titulo, N.REFEICOES[i]));

module.exports = { IDIOMAS, PRO, ALUNOS, PAPEIS, TEXTOS, ALIMENTOS, REFEICOES, FICHA, LESAO, RASCUNHO };
