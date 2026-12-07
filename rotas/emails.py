"""E-mails automáticos do profissional (boas-vindas e ajuda para chegar ao primeiro aluno).

Envio por SMTP (Brevo, Resend, Gmail...): configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS e EMAIL_REMETENTE.
Sem SMTP configurado, nada é enviado. A fila roda sozinha a cada 15 min, puxada pelas próprias requisições.
Cada e-mail tem uma janela de tempo: quem se cadastrou antes de existir o envio não recebe boas-vindas atrasadas."""
import logging
import os
import smtplib
import threading
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from flask import Blueprint, current_app, render_template, request
from itsdangerous import BadSignature, URLSafeSerializer
from jinja2 import Environment, select_autoescape
from markupsafe import escape

from db import get_db, NOME_ALUNO_DEMO
from rotas.emails_idiomas import EMAILS as EMAILS_IDIOMAS, RODAPES as RODAPES_IDIOMAS
from traducao import IDIOMAS as IDIOMAS_SITE

emails_bp = Blueprint('emails', __name__)
log = logging.getLogger('pumpo.emails')

NOME_DEMO = NOME_ALUNO_DEMO
LIMITE_FREE = int(os.environ.get('FREE_LIMITE_ALUNOS', '5'))
IDIOMAS = tuple(IDIOMAS_SITE)
_ultima_rodada = 0.0
_trava = threading.Lock()


def init_tabelas(conn):
    for col in ("criado_em TEXT", "idioma TEXT", "emails_off INTEGER DEFAULT 0", "visto_em TEXT"):
        try:
            conn.execute(f"ALTER TABLE usuarios ADD COLUMN {col}")
        except Exception:
            pass
    conn.execute("""CREATE TABLE IF NOT EXISTS emails_enviados (usuario_id INTEGER NOT NULL, tipo TEXT NOT NULL,
                    enviado_em TEXT, PRIMARY KEY (usuario_id, tipo))""")


def smtp_ativo():
    return bool(os.environ.get('SMTP_HOST') and os.environ.get('EMAIL_REMETENTE'))


# ---------- conteúdo ----------
# Cada e-mail: assunto, prévia, parágrafos, texto do botão, caminho do botão. {nome}, {aluno} e {n} são trocados.
E = {
    'boas_vindas': {
        'caminho': '/org_panel',
        'pt': ("Seu Pumpo está pronto, {nome}", "Cadastre o primeiro aluno e mande o app para o celular dele hoje.",
               ["Oi, {nome}! Que bom ter você aqui.",
                "O Pumpo junta a dieta e o treino dos seus alunos num app no celular deles. Seus 5 primeiros alunos são por nossa conta, para sempre.",
                "O melhor jeito de começar é com um aluno de verdade: cadastre, monte a dieta ou o treino e envie o acesso. Leva uns 5 minutos."],
               "Cadastrar meu primeiro aluno"),
        'en': ("Your Pumpo is ready, {nome}", "Add your first client and send the app to their phone today.",
               ["Hi {nome}! Great to have you here.",
                "Pumpo brings your clients' diet and workouts together in an app on their phone. Your first 5 clients are on us, forever.",
                "The best way to start is with a real client: add them, build their diet or workout and send the access. It takes about 5 minutes."],
               "Add my first client"),
        'es': ("Tu Pumpo está listo, {nome}", "Registra a tu primer alumno y envía la app a su celular hoy.",
               ["¡Hola, {nome}! Qué bueno tenerte aquí.",
                "Pumpo junta la dieta y el entrenamiento de tus alumnos en una app en su celular. Tus 5 primeros alumnos van por nuestra cuenta, para siempre.",
                "La mejor forma de empezar es con un alumno real: regístralo, arma su dieta o entrenamiento y envía el acceso. Toma unos 5 minutos."],
               "Registrar a mi primer alumno"),
        'zh': ("{nome}，你的 Pumpo 已准备好", "今天就添加第一位学员，把应用发到他的手机上。",
               ["{nome}，你好！欢迎加入。",
                "Pumpo 把学员的饮食和训练放进他们手机上的同一个应用里。前 5 位学员永久免费。",
                "最好的开始方式是用一位真实学员：添加他、制定饮食或训练计划，然后发送访问。大约只需 5 分钟。"],
               "添加第一位学员"),
        'ja': ("{nome}さん、Pumpoの準備ができました", "最初のクライアントを登録して、今日アプリをスマホに届けましょう。",
               ["{nome}さん、ようこそ！",
                "Pumpoはクライアントの食事とトレーニングを、スマホのひとつのアプリにまとめます。最初の5人はずっと無料です。",
                "実際のクライアントで始めるのが一番です。登録して、食事かトレーニングを作り、アクセスを送るだけ。5分ほどで終わります。"],
               "最初のクライアントを登録"),
    },
    'sem_aluno_d1': {
        'caminho': '/org_panel',
        'pt': ("Seu primeiro aluno em 3 passos", "Nome, objetivo e peso. O resto você completa depois.",
               ["Oi, {nome}! Vi que você ainda não cadastrou nenhum aluno. É rápido:",
                "1. Cadastre: só nome, objetivo e peso.\n2. Monte a dieta ou o treino, do zero ou com um modelo.\n3. Toque em \"Enviar app\": ele recebe o link e o código pelo WhatsApp.",
                "Dica: comece por aquele aluno que vive perguntando se pode trocar o arroz."],
               "Cadastrar agora"),
        'en': ("Your first client in 3 steps", "Name, goal and weight. Fill in the rest later.",
               ["Hi {nome}! I noticed you haven't added a client yet. It's quick:",
                "1. Add them: just name, goal and weight.\n2. Build the diet or workout, from scratch or from a template.\n3. Tap \"Send app\": they get the link and code on WhatsApp.",
                "Tip: start with the client who keeps asking if they can swap the rice."],
               "Add a client now"),
        'es': ("Tu primer alumno en 3 pasos", "Nombre, objetivo y peso. El resto lo completas después.",
               ["¡Hola, {nome}! Vi que aún no registraste ningún alumno. Es rápido:",
                "1. Regístralo: solo nombre, objetivo y peso.\n2. Arma la dieta o el entrenamiento, desde cero o con una plantilla.\n3. Toca \"Enviar app\": recibe el enlace y el código por WhatsApp.",
                "Consejo: empieza por ese alumno que siempre pregunta si puede cambiar el arroz."],
               "Registrar ahora"),
        'zh': ("三步添加第一位学员", "只需姓名、目标和体重，其余稍后补充。",
               ["{nome}，你好！你还没有添加学员。其实很快：",
                "1. 添加学员：只需姓名、目标和体重。\n2. 制定饮食或训练计划，可以从零开始或使用模板。\n3. 点击“发送 App”：学员会在 WhatsApp 收到链接和代码。",
                "小建议：从那个总问“米饭能不能换”的学员开始。"],
               "立即添加"),
        'ja': ("3ステップで最初のクライアント", "名前、目標、体重だけ。残りは後で。",
               ["{nome}さん、まだクライアントが登録されていないようです。すぐにできます：",
                "1. 登録：名前、目標、体重だけ。\n2. 食事かトレーニングを作成（ゼロからでもテンプレートからでも）。\n3.「アプリを送信」をタップ：WhatsAppでリンクとコードが届きます。",
                "ヒント：「ご飯を替えてもいい？」とよく聞いてくるクライアントから始めましょう。"],
               "今すぐ登録"),
    },
    'nao_enviou_d3': {
        'caminho': '/org_panel',
        'pt': ("Falta um toque para {aluno} ver o plano", "O plano está pronto, mas ainda não chegou no celular.",
               ["Oi, {nome}! {aluno} já está cadastrado no Pumpo, mas ainda não recebeu o acesso ao app.",
                "No card do aluno, toque em \"Enviar app\". Ele recebe pelo WhatsApp um link que já entra direto, e o plano aparece no celular com a sua marca.",
                "A partir daí você vê quando ele treinou e é avisado se ele sumir."],
               "Enviar o acesso"),
        'en': ("One tap left for {aluno} to see the plan", "The plan is ready, but it hasn't reached their phone yet.",
               ["Hi {nome}! {aluno} is already in Pumpo but hasn't received app access yet.",
                "On their card, tap \"Send app\". They get a WhatsApp link that signs them right in, and the plan shows up on their phone with your branding.",
                "From then on you see when they trained and get alerted if they drop off."],
               "Send the access"),
        'es': ("Falta un toque para que {aluno} vea el plan", "El plan está listo, pero aún no llegó al celular.",
               ["¡Hola, {nome}! {aluno} ya está en Pumpo, pero todavía no recibió el acceso a la app.",
                "En la tarjeta del alumno, toca \"Enviar app\". Recibe por WhatsApp un enlace que entra directo, y el plan aparece en su celular con tu marca.",
                "Desde ahí ves cuándo entrenó y te avisamos si desaparece."],
               "Enviar el acceso"),
        'zh': ("只差一步，{aluno} 就能看到计划", "计划已经准备好，但还没发到学员手机上。",
               ["{nome}，你好！{aluno} 已经在 Pumpo 里了，但还没收到应用访问。",
                "在学员卡片上点击“发送 App”。学员会在 WhatsApp 收到可直接登录的链接，计划会带着你的品牌出现在他的手机上。",
                "之后你能看到他什么时候训练，他掉队时也会提醒你。"],
               "发送访问"),
        'ja': ("{aluno}さんがプランを見るまで、あとワンタップ", "プランはできていますが、まだスマホに届いていません。",
               ["{nome}さん、{aluno}さんはPumpoに登録済みですが、まだアプリへのアクセスを受け取っていません。",
                "クライアントのカードで「アプリを送信」をタップ。WhatsAppにそのままログインできるリンクが届き、あなたのブランドでプランがスマホに表示されます。",
                "その後はトレーニングした日がわかり、来なくなったらお知らせします。"],
               "アクセスを送る"),
    },
    'sem_aluno_d5': {
        'caminho': '/org_panel',
        'pt': ("Seu aluno não precisa instalar nada", "E você não precisa migrar ninguém de uma vez. Comece com um.",
               ["Oi, {nome}! Muita gente trava no começo achando que vai dar trabalho. Não precisa:",
                "• O aluno toca num link e o app abre no celular dele.\n• Você não precisa mudar todos de uma vez: teste com um aluno só.\n• Até 5 alunos é grátis, sem prazo.",
                "Se quiser, responda este e-mail que a gente te ajuda a montar o primeiro plano."],
               "Abrir o Pumpo"),
        'en': ("Your client doesn't need to install anything", "And you don't have to move everyone at once. Start with one.",
               ["Hi {nome}! A lot of people stall at the start thinking it'll be work. It won't:",
                "• Your client taps a link and the app opens on their phone.\n• You don't have to switch everyone at once: try it with one client.\n• Up to 5 clients is free, with no time limit.",
                "If you'd like, just reply to this email and we'll help you build the first plan."],
               "Open Pumpo"),
        'es': ("Tu alumno no necesita instalar nada", "Y no tienes que migrar a todos de una vez. Empieza con uno.",
               ["¡Hola, {nome}! Mucha gente se frena al principio pensando que dará trabajo. No hace falta:",
                "• El alumno toca un enlace y la app se abre en su celular.\n• No tienes que cambiar a todos de una vez: prueba con un solo alumno.\n• Hasta 5 alumnos es gratis, sin plazo.",
                "Si quieres, responde este correo y te ayudamos a armar el primer plan."],
               "Abrir Pumpo"),
        'zh': ("你的学员什么都不用安装", "也不用一次迁移所有人，从一位开始。",
               ["{nome}，你好！很多人一开始觉得会很麻烦而停下来。其实不会：",
                "• 学员点一下链接，应用就在手机上打开。\n• 不用一次换掉所有学员：先用一位试试。\n• 5 位学员以内永久免费。",
                "需要的话，直接回复这封邮件，我们帮你一起做第一个计划。"],
               "打开 Pumpo"),
        'ja': ("クライアントは何もインストール不要です", "全員を一度に移す必要もありません。まずは1人から。",
               ["{nome}さん、最初は大変そうだと止まってしまう方が多いのですが、心配いりません：",
                "• クライアントはリンクをタップするだけでスマホでアプリが開きます。\n• 全員を一度に移す必要はありません。まずは1人で試してください。\n• 5人までは期限なしで無料です。",
                "よければこのメールに返信してください。最初のプラン作りをお手伝いします。"],
               "Pumpoを開く"),
    },
    'quase_limite': {
        'caminho': '/assinatura',
        'pt': ("Você está perto do limite do plano grátis", "Seus alunos e planos continuam iguais, só o limite aumenta.",
               ["Oi, {nome}! Você já tem {n} alunos no Pumpo. O plano grátis vai até 5.",
                "Quando precisar de mais, o Essencial libera 10 alunos e fotos de refeição sem limite, por R$ 59/mês. Sem fidelidade: você cancela direto no painel.",
                "Nada do que você já montou se perde na troca."],
               "Ver os planos"),
        'en': ("You're close to the free plan limit", "Your clients and plans stay the same, only the limit goes up.",
               ["Hi {nome}! You already have {n} clients in Pumpo. The free plan goes up to 5.",
                "When you need more, the Essential plan unlocks 10 clients and unlimited meal photos. No lock-in: cancel right from the dashboard.",
                "Nothing you've built is lost when you switch."],
               "See the plans"),
        'es': ("Estás cerca del límite del plan gratis", "Tus alumnos y planes siguen iguales, solo sube el límite.",
               ["¡Hola, {nome}! Ya tienes {n} alumnos en Pumpo. El plan gratis llega hasta 5.",
                "Cuando necesites más, el plan Esencial libera 10 alumnos y fotos de comidas sin límite. Sin permanencia: cancelas desde el panel.",
                "Nada de lo que ya armaste se pierde al cambiar."],
               "Ver los planes"),
        'zh': ("你快到免费版的上限了", "学员和计划都保持不变，只是上限提高。",
               ["{nome}，你好！你在 Pumpo 已经有 {n} 位学员，免费版最多 5 位。",
                "需要更多时，基础方案可管理 10 位学员并不限次数拍照识别餐食。没有合约，可直接在面板取消。",
                "切换方案后，你已经做好的内容都会保留。"],
               "查看方案"),
        'ja': ("無料プランの上限が近づいています", "クライアントやプランはそのまま、上限だけが増えます。",
               ["{nome}さん、Pumpoのクライアントはすでに{n}人です。無料プランは5人までです。",
                "さらに必要になったら、エッセンシャルプランで10人と食事写真の無制限分析が使えます。縛りはなく、パネルからいつでも解約できます。",
                "切り替えても、作ったものは何も失われません。"],
               "プランを見る"),
    },
    'aluno_entrou': {
        'caminho': '/org_panel',
        'pt': ("{entrou} já está usando o seu app", "Seu primeiro aluno entrou. Agora o Pumpo trabalha junto com você.",
               ["Oi, {nome}! {entrou} acabou de entrar no app pelo link que você mandou. O plano já está no celular, com a sua marca.",
                "A partir de agora você vê no painel quando ele treina, o peso e as fotos do diário. Se ele ficar dias sem aparecer, o Pumpo te avisa.",
                "O próximo passo é repetir com os outros alunos. Até 5 é grátis, sem prazo."],
               "Cadastrar o próximo aluno"),
        'en': ("{entrou} is already using your app", "Your first client is in. Now Pumpo works alongside you.",
               ["Hi {nome}! {entrou} just opened the app from the link you sent. The plan is on their phone, with your branding.",
                "From now on you see on the dashboard when they train, their weight and diary photos. If they go quiet for days, Pumpo lets you know.",
                "Next step: do the same with your other clients. Up to 5 is free, with no time limit."],
               "Add the next client"),
        'es': ("{entrou} ya está usando tu app", "Tu primer alumno entró. Ahora Pumpo trabaja contigo.",
               ["¡Hola, {nome}! {entrou} acaba de entrar en la app con el enlace que le enviaste. El plan ya está en su celular, con tu marca.",
                "Desde ahora ves en el panel cuándo entrena, su peso y las fotos del diario. Si pasa días sin aparecer, Pumpo te avisa.",
                "El siguiente paso es repetir con tus otros alumnos. Hasta 5 es gratis, sin plazo."],
               "Registrar el próximo alumno"),
        'zh': ("{entrou} 已经在用你的 App 了", "你的第一位学员已进入。现在 Pumpo 和你一起工作。",
               ["{nome}，你好！{entrou} 刚刚通过你发的链接进入了应用，计划已经带着你的品牌出现在他的手机上。",
                "从现在起，你能在面板上看到他何时训练、体重和饮食日记照片。如果他好几天没出现，Pumpo 会提醒你。",
                "下一步：对其他学员也这样做。5 位以内永久免费。"],
               "添加下一位学员"),
        'ja': ("{entrou}さんがもうアプリを使っています", "最初のクライアントが参加しました。ここからはPumpoが一緒に動きます。",
               ["{nome}さん、{entrou}さんが送ったリンクからアプリに入りました。プランはあなたのブランドでスマホに届いています。",
                "これからはトレーニングした日、体重、日記の写真がパネルで見られます。何日も来なくなったらPumpoがお知らせします。",
                "次は他のクライアントにも同じように送りましょう。5人までは期限なしで無料です。"],
               "次のクライアントを登録"),
    },
    'sumiu_d14': {
        'caminho': '/org_panel',
        'pt': ("Seus alunos continuam no app, {nome}", "Veja o que aconteceu desde a sua última visita.",
               ["Oi, {nome}! Faz duas semanas que você não abre o painel do Pumpo.",
                "Treinos registrados pelos seus alunos nesse tempo: {treinos}. Feedbacks, fotos do diário e o alerta de quem parou estão te esperando.",
                "Uma olhada rápida já mostra quem está em dia e quem precisa de um empurrão."],
               "Abrir o painel"),
        'en': ("Your clients are still in the app, {nome}", "See what happened since your last visit.",
               ["Hi {nome}! It has been two weeks since you last opened your Pumpo dashboard.",
                "Workouts logged by your clients in that time: {treinos}. Feedback, diary photos and the alert for who stopped are waiting for you.",
                "A quick look shows who is on track and who needs a nudge."],
               "Open the dashboard"),
        'es': ("Tus alumnos siguen en la app, {nome}", "Mira lo que pasó desde tu última visita.",
               ["¡Hola, {nome}! Hace dos semanas que no abres el panel de Pumpo.",
                "Entrenamientos registrados por tus alumnos en este tiempo: {treinos}. Feedbacks, fotos del diario y la alerta de quién paró te están esperando.",
                "Un vistazo rápido muestra quién va al día y quién necesita un empujón."],
               "Abrir el panel"),
        'zh': ("你的学员还在使用 App，{nome}", "看看你上次访问后发生了什么。",
               ["{nome}，你好！你已经两周没有打开 Pumpo 面板了。",
                "这段时间你的学员记录的训练次数：{treinos}。反馈、饮食日记照片和停练提醒都在等你查看。",
                "快速看一眼，就知道谁在坚持、谁需要推一把。"],
               "打开面板"),
        'ja': ("クライアントはまだアプリを使っています、{nome}さん", "前回のアクセスから何があったか見てみましょう。",
               ["{nome}さん、Pumpoのパネルを2週間開いていません。",
                "この間にクライアントが記録したトレーニング：{treinos}回。フィードバック、日記の写真、止まった人のアラートが待っています。",
                "さっと見るだけで、順調な人と後押しが必要な人がわかります。"],
               "パネルを開く"),
    },
}
RODAPE = {
    'pt': ("Você recebe este e-mail porque criou uma conta no Pumpo.", "Não quero mais receber estes e-mails"),
    'en': ("You're getting this email because you created a Pumpo account.", "Stop sending me these emails"),
    'es': ("Recibes este correo porque creaste una cuenta en Pumpo.", "No quiero recibir más estos correos"),
    'zh': ("你收到这封邮件，是因为你注册了 Pumpo 账户。", "不再接收此类邮件"),
    'ja': ("Pumpoのアカウントを作成されたため、このメールをお送りしています。", "今後このメールを受け取らない"),
}
# hi, ar, fr, bn, ru, id, de
for _tipo, _textos in EMAILS_IDIOMAS.items():
    E[_tipo].update(_textos)
RODAPE.update(RODAPES_IDIOMAS)

MODELO = """<!doctype html><html dir="{{ dir or 'ltr' }}"><body style="margin:0;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#0b1324">
<div style="display:none;max-height:0;overflow:hidden">{{ previa }}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:28px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:16px;padding:28px">
<tr><td style="padding-bottom:18px"><img src="{{ base }}/static/icones/icone-192.png" width="30" height="30" alt="" style="border-radius:8px;vertical-align:middle">
<b style="font-size:20px;vertical-align:middle;margin-left:8px">Pumpo</b></td></tr>
{% for p in paragrafos %}<tr><td style="font-size:16px;line-height:1.55;padding-bottom:14px">{{ p | safe }}</td></tr>{% endfor %}
<tr><td style="padding:10px 0 4px"><a href="{{ link }}" style="display:inline-block;background:#c6f432;color:#0b1324;font-weight:bold;text-decoration:none;padding:13px 22px;border-radius:999px;font-size:16px">{{ botao }}</a></td></tr>
</table>
<p style="max-width:520px;font-size:12px;color:#6b7280;line-height:1.5;margin:16px auto 0">{{ rodape }}{% if sair %}<br><a href="{{ sair }}" style="color:#6b7280">{{ sair_txt }}</a>{% endif %}</p>
</td></tr></table></body></html>"""


# Jinja próprio: o envio roda em segundo plano, fora de uma requisição do Flask
_JINJA = Environment(autoescape=select_autoescape(default_for_string=True))


def _serializer():
    return URLSafeSerializer(current_app.secret_key, salt='emails-sair')


def montar(tipo, lang, dados, base):
    lang = lang if lang in IDIOMAS else 'pt'
    assunto, previa, paragrafos, botao = E[tipo][lang]
    fmt = lambda t: t.format(**dados)
    sair = f"{base}/emails/sair?t={_serializer().dumps(dados['id'])}"
    paras = [str(escape(fmt(p))).replace('\n', '<br>') for p in paragrafos]  # texto escapado; só a quebra de linha vira HTML
    html = _JINJA.from_string(MODELO).render(base=base, previa=fmt(previa), paragrafos=paras, botao=botao,
                                  link=base + E[tipo]['caminho'], rodape=RODAPE[lang][0], sair=sair, sair_txt=RODAPE[lang][1],
                                  dir=IDIOMAS_SITE[lang].get('dir'))
    texto = '\n\n'.join(fmt(p) for p in paragrafos) + f"\n\n{botao}: {base}{E[tipo]['caminho']}\n\n{RODAPE[lang][1]}: {sair}"
    return fmt(assunto), html, texto, sair


def enviar(para, assunto, html, texto, sair):
    msg = EmailMessage()
    msg['Subject'] = assunto
    msg['From'] = formataddr(('Pumpo', os.environ['EMAIL_REMETENTE']))
    msg['To'] = para
    msg['Message-ID'] = make_msgid(domain=os.environ['EMAIL_REMETENTE'].split('@')[-1])
    if os.environ.get('CONTATO_EMAIL'):
        msg['Reply-To'] = os.environ['CONTATO_EMAIL']
    if sair:
        msg['List-Unsubscribe'] = f'<{sair}>'
    msg.set_content(texto)
    msg.add_alternative(html, subtype='html')
    porta = int(os.environ.get('SMTP_PORT', '587'))
    classe = smtplib.SMTP_SSL if porta == 465 else smtplib.SMTP
    with classe(os.environ['SMTP_HOST'], porta, timeout=20) as s:
        if porta != 465:
            s.starttls()
        if os.environ.get('SMTP_USER'):
            s.login(os.environ['SMTP_USER'], os.environ.get('SMTP_PASS', ''))
        s.send_message(msg)


# ---------- quem recebe o quê ----------

def pendentes(conn, agora=None):
    """Lista (usuario, tipo, dados) que devem receber e-mail agora."""
    agora = agora or datetime.now()
    saida = []
    donos = conn.execute("""SELECT id, nome_completo, email, username, criado_em, idioma, plano, visto_em FROM usuarios
                            WHERE role IN ('comum', 'organizacao') AND status = 1 AND COALESCE(emails_off, 0) = 0
                            AND criado_em IS NOT NULL""").fetchall()
    for u in donos:
        email = u['email'] or (u['username'] if '@' in (u['username'] or '') else None)
        if not email:
            continue
        idade = agora - datetime.fromisoformat(u['criado_em'])
        ja = {r['tipo'] for r in conn.execute("SELECT tipo FROM emails_enviados WHERE usuario_id = ?", (u['id'],))}
        reais = conn.execute("SELECT id, nome, codigo_acesso FROM alunos WHERE org_id = ? AND nome != ? ORDER BY id",
                             (u['id'], NOME_DEMO)).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM alunos WHERE org_id = ?", (u['id'],)).fetchone()[0]  # o limite conta todos, inclusive o de exemplo
        nome = (u['nome_completo'] or '').strip().split(' ')[0] or email.split('@')[0]
        dados = {'id': u['id'], 'nome': nome, 'aluno': reais[0]['nome'].strip().split(' ')[0] if reais else '', 'n': total}
        h = idade.total_seconds() / 3600
        ids = [a['id'] for a in reais]
        marcas = ','.join('?' * len(ids))
        # primeira vez que um aluno de verdade entrou (sessão no app ou treino registrado)
        entrou = ids and conn.execute(f"""SELECT a.nome, x.quando FROM (SELECT aluno_id, criado_em AS quando FROM aluno_sessoes
                                          UNION ALL SELECT aluno_id, data FROM treinos_concluidos) x
                                          JOIN alunos a ON a.id = x.aluno_id WHERE a.id IN ({marcas})
                                          ORDER BY x.quando LIMIT 1""", ids).fetchone()
        dados['entrou'] = entrou['nome'].strip().split(' ')[0] if entrou else ''
        # só comemora entrada recente: quem já tinha aluno ativo antes deste e-mail existir não recebe "acabou de entrar"
        entrou_agora = bool(entrou and entrou['quando'] and entrou['quando'][:10] >= (agora - timedelta(days=3)).date().isoformat())
        # visto_em é gravado uma vez por dia em qualquer requisição logada (app.py)
        visto = u['visto_em']
        sumiu = bool(ids and visto and visto <= (agora - timedelta(days=14)).date().isoformat())
        if sumiu:
            dados['treinos'] = conn.execute(f"SELECT COUNT(*) FROM treinos_concluidos WHERE aluno_id IN ({marcas}) AND data >= ?",
                                            (*ids, visto)).fetchone()[0]

        def quer(tipo, cond):
            if cond and tipo not in ja:
                saida.append((u, email, tipo, dados))
                return True
            return False

        # uma coisa por vez: no máximo um e-mail por rodada para cada pessoa
        (quer('boas_vindas', h < 48)
         or quer('sem_aluno_d1', 20 <= h < 96 and not reais and 'boas_vindas' in ja)
         or quer('nao_enviou_d3', 72 <= h < 192 and reais and not any(a['codigo_acesso'] for a in reais))
         or quer('sem_aluno_d5', 120 <= h < 240 and not reais)
         or quer('aluno_entrou', entrou_agora)
         or quer('quase_limite', (u['plano'] or 'free') == 'free' and total >= LIMITE_FREE - 1)
         or quer('sumiu_d14', sumiu))
    return saida


def rodar_fila(app, base):
    with app.app_context():
        conn = get_db()
        try:
            for u, email, tipo, dados in pendentes(conn):
                # reserva antes de enviar: com 2 workers, só um consegue gravar a linha
                cur = conn.execute("INSERT OR IGNORE INTO emails_enviados (usuario_id, tipo, enviado_em) VALUES (?, ?, ?)",
                                   (u['id'], tipo, datetime.now().isoformat(timespec='seconds')))
                conn.commit()
                if not cur.rowcount:
                    continue
                try:
                    enviar(email, *montar(tipo, u['idioma'], dados, base))
                    log.info('e-mail %s enviado para usuário %s', tipo, u['id'])
                except Exception as e:
                    log.warning('falha ao enviar %s para %s: %s', tipo, u['id'], e)
                    conn.execute("DELETE FROM emails_enviados WHERE usuario_id = ? AND tipo = ?", (u['id'], tipo))
                    conn.commit()
        finally:
            conn.close()


def talvez_rodar():
    """Registrar em app.before_request: dispara a fila no máximo a cada 15 min, em segundo plano."""
    global _ultima_rodada
    if not smtp_ativo() or request.endpoint == 'static' or time.time() - _ultima_rodada < 900:
        return
    with _trava:
        if time.time() - _ultima_rodada < 900:
            return
        _ultima_rodada = time.time()
    base = (os.environ.get('PUBLIC_URL') or request.url_root).rstrip('/')
    threading.Thread(target=rodar_fila, args=(current_app._get_current_object(), base), daemon=True).start()


def marcar_cadastro(conn, usuario_id):
    """Chamado na criação da conta: data de início da sequência e idioma que a pessoa usava no site."""
    lang = request.cookies.get('lang', 'pt') if request else 'pt'
    conn.execute("UPDATE usuarios SET criado_em = ?, idioma = ? WHERE id = ?",
                 (datetime.now().isoformat(timespec='seconds'), lang if lang in IDIOMAS else 'pt', usuario_id))


@emails_bp.route('/emails/sair')
def sair():
    try:
        uid = int(_serializer().loads(request.args.get('t', '')))
    except (BadSignature, ValueError, TypeError):
        return "Link inválido.", 400
    conn = get_db()
    conn.execute("UPDATE usuarios SET emails_off = 1 WHERE id = ?", (uid,))
    conn.commit()
    conn.close()
    return render_template('emails_sair.html')


def enviar_transacional(para, assunto, previa, paragrafos, botao, link, rodape, direcao=None):
    """E-mail de conta (senha, aviso de acesso): sai mesmo para quem desligou os e-mails de dicas, sem link de descadastro.
    Os parágrafos já vêm formatados; são escapados aqui."""
    paras = [str(escape(p)).replace('\n', '<br>') for p in paragrafos]
    base = (os.environ.get('PUBLIC_URL') or '').rstrip('/') or link.split('/', 3)[0] + '//' + link.split('/', 3)[2]
    html = _JINJA.from_string(MODELO).render(base=base, previa=previa, paragrafos=paras, botao=botao, link=link,
                                             rodape=rodape, sair='', sair_txt='', dir=direcao)
    texto = '\n\n'.join(paragrafos) + f"\n\n{botao}: {link}\n\n{rodape}"
    enviar(para, assunto, html, texto, '')
