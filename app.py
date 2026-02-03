from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from functools import wraps
from gerar_pdf import gerar_pdf_relatorio
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'sua-chave-secreta-super-segura-v3-2026'

basedir = os.path.abspath(os.path.dirname(__file__))
os.makedirs(os.path.join(basedir, 'database'), exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'database', 'caixa_v3.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ==================== CONTEXT PROCESSORS ====================

@app.context_processor
def inject_user():
    if 'user_id' in session:
        usuario = db.session.get(Usuario, session['user_id'])
        return dict(usuario_logado=usuario)
    return dict(usuario_logado=None)

@app.context_processor
def utility_processor():
    def calcular_totais_caixa_template(caixa):
        return calcular_totais_caixa(caixa)
    return dict(calcular_totais_caixa=calcular_totais_caixa_template)

@app.context_processor
def inject_now():
    return {'now': datetime.now}

# ==================== MODELS ====================

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False, unique=True)
    senha = db.Column(db.String(200), nullable=False)
    perfil = db.Column(db.String(20), default='OPERADOR')
    acesso_dashboard = db.Column(db.Boolean, default=False)
    acesso_configuracoes = db.Column(db.Boolean, default=False)
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

class Caixa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.Date, nullable=False)
    turno = db.Column(db.String(20), nullable=False)
    operador_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    saldo_inicial = db.Column(db.Float, default=0)
    saldo_final = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='ABERTO')
    hora_abertura = db.Column(db.DateTime, default=datetime.utcnow)
    hora_fechamento = db.Column(db.DateTime)
    operador = db.relationship('Usuario', backref='caixas')

class FormaPagamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False, unique=True)
    ativo = db.Column(db.Boolean, default=True)

class BandeiraCartao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False, unique=True)
    ativo = db.Column(db.Boolean, default=True)

class CategoriaDespesa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    ativo = db.Column(db.Boolean, default=True)

class Motoboy(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    taxa_padrao = db.Column(db.Float, default=5.00)
    ativo = db.Column(db.Boolean, default=True)

class Venda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caixa_id = db.Column(db.Integer, db.ForeignKey('caixa.id'))
    tipo = db.Column(db.String(20), nullable=False)
    numero = db.Column(db.Integer)
    total = db.Column(db.Float, nullable=False)
    emitiu_nota = db.Column(db.Boolean, default=False)
    observacao = db.Column(db.Text)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    caixa = db.relationship('Caixa', backref='vendas')

class PagamentoVenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey('venda.id'))
    forma_pagamento_id = db.Column(db.Integer, db.ForeignKey('forma_pagamento.id'))
    bandeira_id = db.Column(db.Integer, db.ForeignKey('bandeira_cartao.id'))
    valor = db.Column(db.Float, nullable=False)
    observacao = db.Column(db.String(200))
    venda = db.relationship('Venda', backref='pagamentos')
    forma_pagamento = db.relationship('FormaPagamento')
    bandeira = db.relationship('BandeiraCartao')

class Delivery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caixa_id = db.Column(db.Integer, db.ForeignKey('caixa.id'))
    cliente = db.Column(db.String(100), nullable=False)
    endereco = db.Column(db.String(200))
    telefone = db.Column(db.String(20))
    total = db.Column(db.Float, nullable=False)
    taxa_entrega = db.Column(db.Float, default=0)
    motoboy_id = db.Column(db.Integer, db.ForeignKey('motoboy.id'))
    emitiu_nota = db.Column(db.Boolean, default=False)
    observacao = db.Column(db.Text)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    caixa = db.relationship('Caixa', backref='deliveries')
    motoboy = db.relationship('Motoboy')

class PagamentoDelivery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    delivery_id = db.Column(db.Integer, db.ForeignKey('delivery.id'))
    forma_pagamento_id = db.Column(db.Integer, db.ForeignKey('forma_pagamento.id'))
    valor = db.Column(db.Float, nullable=False)
    observacao = db.Column(db.String(200))
    delivery = db.relationship('Delivery', backref='pagamentos')
    forma_pagamento = db.relationship('FormaPagamento')

class Despesa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caixa_id = db.Column(db.Integer, db.ForeignKey('caixa.id'))
    tipo = db.Column(db.String(20), nullable=False)
    categoria_id = db.Column(db.Integer, db.ForeignKey('categoria_despesa.id'))
    descricao = db.Column(db.String(200), nullable=False)
    valor = db.Column(db.Float, nullable=False)
    forma_pagamento_id = db.Column(db.Integer, db.ForeignKey('forma_pagamento.id'))
    data_vencimento = db.Column(db.Date)
    status = db.Column(db.String(20), default='PAGO')
    observacao = db.Column(db.Text)
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    caixa = db.relationship('Caixa', backref='despesas')
    categoria = db.relationship('CategoriaDespesa')
    forma_pagamento = db.relationship('FormaPagamento')

class Sangria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    caixa_id = db.Column(db.Integer, db.ForeignKey('caixa.id'))
    valor = db.Column(db.Float, nullable=False)
    motivo = db.Column(db.String(100), nullable=False)
    observacao = db.Column(db.String(200))
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    caixa = db.relationship('Caixa', backref='sangrias')

class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True)
    nome = db.Column(db.String(200), nullable=False)
    categoria = db.Column(db.String(50))
    custo = db.Column(db.Float, default=0)
    preco_venda = db.Column(db.Float, default=0)
    quantidade = db.Column(db.Integer, default=0)
    estoque_minimo = db.Column(db.Integer, default=0)
    estoque_maximo = db.Column(db.Integer, default=0)
    unidade = db.Column(db.String(10), default='UN')
    ativo = db.Column(db.Boolean, default=True)
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

class MovimentacaoEstoque(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'))
    tipo = db.Column(db.String(20), nullable=False)
    quantidade = db.Column(db.Integer, nullable=False)
    valor_unitario = db.Column(db.Float, default=0)
    valor_total = db.Column(db.Float, default=0)
    motivo = db.Column(db.String(100))
    observacao = db.Column(db.Text)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'))
    data_hora = db.Column(db.DateTime, default=datetime.utcnow)
    produto = db.relationship('Produto', backref='movimentacoes')
    usuario = db.relationship('Usuario')

# ==================== DECORATORS ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, faça login primeiro.', 'warning')
            return redirect(url_for('login'))
        
        # Verificar se caixa ainda existe e está aberto
        if 'caixa_id' in session:
            caixa = db.session.get(Caixa, session['caixa_id'])
            if not caixa:
                flash('Caixa não encontrado. Por favor, faça login novamente.', 'danger')
                session.clear()
                return redirect(url_for('login'))
        
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        usuario = db.session.get(Usuario, session['user_id'])
        if not usuario or not usuario.acesso_configuracoes:
            flash('Acesso negado. Você não tem permissão para acessar esta área.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def admin_dashboard_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))

        usuario = db.session.get(Usuario, session['user_id'])

        if not usuario or usuario.perfil != 'ADMIN':
            flash('Acesso restrito ao administrador.', 'danger')
            return redirect(url_for('vendas'))

        return f(*args, **kwargs)
    return decorated_function




# ==================== ROUTES - AUTH ====================


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('vendas'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        nome = request.form.get('operador')
        senha = request.form.get('senha')
        acao = request.form.get('acao', 'novo')
        
        usuario = Usuario.query.filter_by(nome=nome, ativo=True).first()
        
        if usuario and check_password_hash(usuario.senha, senha):
            
            # ACESSAR CAIXA EXISTENTE
            if acao == 'acessar':
                caixa_id = int(request.form.get('caixa_id'))
                caixa = db.session.get(Caixa, caixa_id)
                
                if not caixa:
                    flash('Caixa não encontrado!', 'danger')
                    return redirect(url_for('login'))
                
                # Verificar permissões
                # Caixa FECHADO: somente ADMIN
                if caixa.status == 'FECHADO' and usuario.perfil != 'ADMIN':
                    flash('Caixa fechado. Apenas o ADMIN pode acessar.', 'danger')
                    return redirect(url_for('login'))

# Caixa ABERTO: ADMIN e OPERADOR podem acessar

                
                # Restaurar sessão com TODAS as informações
                session['user_id'] = usuario.id
                session['user_nome'] = usuario.nome
                session['caixa_id'] = caixa.id
                session['turno'] = caixa.turno
                session['data'] = caixa.data.strftime('%Y-%m-%d')
                session['saldo_inicial'] = caixa.saldo_inicial
                session['hora_abertura'] = caixa.hora_abertura.strftime('%H:%M:%S')
                
                # Calcular totais atuais
                totais = calcular_totais_caixa(caixa)
                session['total_vendas_atual'] = totais['total_vendas']
                session['total_despesas_atual'] = totais['despesas']
                session['saldo_atual'] = totais['saldo_atual']
                
                flash(f'✅ Bem-vindo de volta, {usuario.nome}! Continuando caixa #{caixa.id} - {caixa.turno}', 'success')
                return redirect(url_for('vendas'))
            
            # ABRIR NOVO CAIXA
            else:
                data = request.form.get('data')
                turno = request.form.get('turno')
                saldo_inicial = float(request.form.get('saldo_inicial', 100))
                
                data_obj = datetime.strptime(data, '%Y-%m-%d').date()
                
                caixa_aberto = Caixa.query.filter_by(data=data_obj, turno=turno, status='ABERTO').first()
                caixa_fechado = Caixa.query.filter_by(data=data_obj, turno=turno, status='FECHADO').first()

                if usuario.perfil == 'ADMIN':
                    if caixa_aberto:
                        caixa_para_usar = caixa_aberto
                        flash(f'Admin assumindo caixa ABERTO - {turno}', 'info')
                    elif caixa_fechado:
                        caixa_fechado.status = 'ABERTO'
                        caixa_fechado.hora_fechamento = None
                        db.session.commit()
                        caixa_para_usar = caixa_fechado
                        flash(f'Caixa FECHADO reaberto pelo Admin', 'warning')
                    else:
                        caixa_para_usar = Caixa(
                            data=data_obj, turno=turno, operador_id=usuario.id,
                            saldo_inicial=saldo_inicial, status='ABERTO'
                        )
                        db.session.add(caixa_para_usar)
                        db.session.commit()
                        flash('✅ Novo caixa aberto com sucesso!', 'success')
                    
                    session['user_id'] = usuario.id
                    session['user_nome'] = usuario.nome
                    session['caixa_id'] = caixa_para_usar.id
                    session['turno'] = turno
                    session['data'] = data
                    session['saldo_inicial'] = caixa_para_usar.saldo_inicial
                    session['hora_abertura'] = caixa_para_usar.hora_abertura.strftime('%H:%M:%S')
                    return redirect(url_for('vendas'))
                else:
                    if caixa_aberto:
                        # Operador pode ENTRAR no caixa aberto
                        session['user_id'] = usuario.id
                        session['user_nome'] = usuario.nome
                        session['caixa_id'] = caixa_aberto.id
                        session['turno'] = caixa_aberto.turno
                        session['data'] = caixa_aberto.data.strftime('%Y-%m-%d')
                        session['saldo_inicial'] = caixa_aberto.saldo_inicial
                        session['hora_abertura'] = caixa_aberto.hora_abertura.strftime('%H:%M:%S')

                        flash(f'✅ Bem-vindo, {usuario.nome}! Caixa do turno {turno} acessado.', 'success')
                        return redirect(url_for('vendas'))

                    if caixa_fechado:
                        flash(f'❌ Já existe um caixa FECHADO para {turno}! Apenas ADMIN pode reabrir.', 'warning')
                        return redirect(url_for('login'))
                    
                    novo_caixa = Caixa(
                        data=data_obj, turno=turno, operador_id=usuario.id,
                        saldo_inicial=saldo_inicial, status='ABERTO'
                    )
                    db.session.add(novo_caixa)
                    db.session.commit()
                    
                    session['user_id'] = usuario.id
                    session['user_nome'] = usuario.nome
                    session['caixa_id'] = novo_caixa.id
                    session['turno'] = turno
                    session['data'] = data
                    session['saldo_inicial'] = novo_caixa.saldo_inicial
                    session['hora_abertura'] = novo_caixa.hora_abertura.strftime('%H:%M:%S')
                    flash('✅ Caixa aberto com sucesso!', 'success')
                    return redirect(url_for('vendas'))
        else:
            flash('❌ Credenciais inválidas!', 'danger')
    
    usuarios = Usuario.query.filter_by(ativo=True).order_by(Usuario.nome).all()
    hoje = datetime.now().date()
    caixas_abertos_hoje = Caixa.query.filter_by(data=hoje, status='ABERTO').order_by(Caixa.turno).all()
    
    return render_template('login.html', usuarios=usuarios, caixas_abertos=caixas_abertos_hoje)


@app.route('/logout')
def logout():
    session.clear()
    flash('Logout realizado com sucesso!', 'info')
    return redirect(url_for('login'))



@app.route('/vendas')
@login_required
def vendas():
    caixa = db.session.get(Caixa, session['caixa_id'])
    vendas = Venda.query.filter_by(caixa_id=session['caixa_id']).order_by(Venda.data_hora.desc()).all()
    formas_pagamento = FormaPagamento.query.filter_by(ativo=True).all()
    bandeiras = BandeiraCartao.query.filter_by(ativo=True).all()
    
    # Calcular totais
    totais = calcular_totais_caixa(caixa)
    
    return render_template('vendas.html', 
                         vendas=vendas, 
                         formas_pagamento=formas_pagamento,
                         bandeiras=bandeiras,
                         totais=totais,
                         caixa=caixa)

@app.route('/vendas/nova', methods=['POST'])
@login_required
def nova_venda():
    try:
        tipo = request.form.get('tipo')
        numero = int(request.form.get('numero', 1))
        total = float(request.form.get('total'))
        emitiu_nota = request.form.get('emitiu_nota') == 'on'
        observacao = request.form.get('observacao', '')
        
        # Criar venda
        venda = Venda(
            caixa_id=session['caixa_id'],
            tipo=tipo,
            numero=numero,
            total=total,
            emitiu_nota=emitiu_nota,
            observacao=observacao
        )
        db.session.add(venda)
        db.session.flush()
        
        # Adicionar pagamentos
        formas = request.form.getlist('forma_pagamento[]')
        valores = request.form.getlist('valor_pagamento[]')
        bandeiras_ids = request.form.getlist('bandeira[]')
        obs_pagamentos = request.form.getlist('obs_pagamento[]')
        
        total_pago = 0
        for i, forma_id in enumerate(formas):
            if forma_id and valores[i]:
                valor = float(valores[i])
                if valor > 0:
                    pagamento = PagamentoVenda(
                        venda_id=venda.id,
                        forma_pagamento_id=int(forma_id),
                        valor=valor,
                        bandeira_id=int(bandeiras_ids[i]) if bandeiras_ids[i] and bandeiras_ids[i] != '' else None,
                        observacao=obs_pagamentos[i] if i < len(obs_pagamentos) else ''
                    )
                    db.session.add(pagamento)
                    total_pago += valor
        
        if abs(total_pago - total) > 0.01:
            db.session.rollback()
            flash('O total dos pagamentos não corresponde ao valor da venda!', 'danger')
            return redirect(url_for('vendas'))
        
        db.session.commit()
        flash('Venda registrada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar venda: {str(e)}', 'danger')
    
    return redirect(url_for('vendas'))

# ==================== ROUTES - DELIVERY ====================

@app.route('/delivery')
@login_required
def delivery():
    caixa = db.session.get(Caixa, session['caixa_id'])
    deliveries = Delivery.query.filter_by(caixa_id=session['caixa_id']).order_by(Delivery.data_hora.desc()).all()
    formas_pagamento = FormaPagamento.query.filter_by(ativo=True).all()
    motoboys = Motoboy.query.filter_by(ativo=True).all()
    
    totais = calcular_totais_caixa(caixa)
    totais_delivery = calcular_totais_delivery(caixa)
    
    return render_template('delivery.html',
                         deliveries=deliveries,
                         formas_pagamento=formas_pagamento,
                         motoboys=motoboys,
                         totais=totais,
                         totais_delivery=totais_delivery,
                         caixa=caixa)

@app.route('/delivery/novo', methods=['POST'])
@login_required
def novo_delivery():
    try:
        cliente = request.form.get('cliente')
        total = float(request.form.get('total'))
        taxa_entrega = float(request.form.get('taxa_entrega', 0))
        motoboy_id = request.form.get('motoboy_id')
        emitiu_nota = request.form.get('emitiu_nota') == 'on'
        observacao = request.form.get('observacao', '')
        
        delivery = Delivery(
            caixa_id=session['caixa_id'],
            cliente=cliente,
            total=total,
            taxa_entrega=taxa_entrega,
            motoboy_id=int(motoboy_id) if motoboy_id else None,
            emitiu_nota=emitiu_nota,
            observacao=observacao
        )
        db.session.add(delivery)
        db.session.flush()
        
        # Adicionar pagamentos
        formas = request.form.getlist('forma_pagamento_delivery[]')
        valores = request.form.getlist('valor_pagamento_delivery[]')
        obs_pagamentos = request.form.getlist('obs_pagamento_delivery[]')
        
        total_com_taxa = total + taxa_entrega
        total_pago = 0
        
        for i, forma_id in enumerate(formas):
            if forma_id and valores[i]:
                valor = float(valores[i])
                if valor > 0:
                    pagamento = PagamentoDelivery(
                        delivery_id=delivery.id,
                        forma_pagamento_id=int(forma_id),
                        valor=valor,
                        observacao=obs_pagamentos[i] if i < len(obs_pagamentos) else ''
                    )
                    db.session.add(pagamento)
                    total_pago += valor
        
        if abs(total_pago - total_com_taxa) > 0.01:
            db.session.rollback()
            flash('O total dos pagamentos não corresponde ao valor total (pedido + taxa)!', 'danger')
            return redirect(url_for('delivery'))
        
        db.session.commit()
        flash('Delivery registrado com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar delivery: {str(e)}', 'danger')
    
    return redirect(url_for('delivery'))

# ==================== ROUTES - DESPESAS ====================

@app.route('/despesas')
@login_required
def despesas():
    caixa = db.session.get(Caixa, session['caixa_id'])
    despesas_list = Despesa.query.filter_by(caixa_id=session['caixa_id']).order_by(Despesa.data_hora.desc()).all()
    categorias = CategoriaDespesa.query.filter_by(ativo=True).all()
    formas_pagamento = FormaPagamento.query.filter_by(ativo=True).all()
    
    totais = calcular_totais_caixa(caixa)
    
    return render_template('despesas.html',
                         despesas=despesas_list,
                         categorias=categorias,
                         formas_pagamento=formas_pagamento,
                         totais=totais,
                         caixa=caixa)

@app.route('/despesas/nova', methods=['POST'])
@login_required
def nova_despesa():
    try:
        tipo = request.form.get('tipo')
        categoria_id = request.form.get('categoria_id')
        descricao = request.form.get('descricao')
        valor = float(request.form.get('valor'))
        forma_pagamento_id = request.form.get('forma_pagamento_id')
        data_vencimento = request.form.get('data_vencimento')
        observacao = request.form.get('observacao', '')
        
        despesa = Despesa(
            caixa_id=session['caixa_id'],
            tipo=tipo,
            categoria_id=int(categoria_id) if categoria_id else None,
            descricao=descricao,
            valor=valor,
            forma_pagamento_id=int(forma_pagamento_id) if forma_pagamento_id else None,
            data_vencimento=datetime.strptime(data_vencimento, '%Y-%m-%d').date() if data_vencimento else None,
            observacao=observacao
        )
        db.session.add(despesa)
        db.session.commit()
        
        flash('Despesa registrada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar despesa: {str(e)}', 'danger')
    
    return redirect(url_for('despesas'))

# ==================== ROUTES - SANGRIA ====================

@app.route('/sangria')
@login_required
def sangria():
    caixa = db.session.get(Caixa, session['caixa_id'])
    sangrias_list = Sangria.query.filter_by(caixa_id=session['caixa_id']).order_by(Sangria.data_hora.desc()).all()
    
    totais = calcular_totais_caixa(caixa)
    
    return render_template('sangria.html',
                         sangrias=sangrias_list,
                         totais=totais,
                         caixa=caixa)

@app.route('/sangria/nova', methods=['POST'])
@login_required
def nova_sangria():
    try:
        valor = float(request.form.get('valor'))
        motivo = request.form.get('motivo')
        observacao = request.form.get('observacao', '')
        
        sangria_obj = Sangria(
            caixa_id=session['caixa_id'],
            valor=valor,
            motivo=motivo,
            observacao=observacao
        )
        db.session.add(sangria_obj)
        db.session.commit()
        
        flash('Sangria registrada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar sangria: {str(e)}', 'danger')
    
    return redirect(url_for('sangria'))

# ==================== ROUTES - ESTOQUE ====================

@app.route('/estoque')
@login_required
def estoque():
    produtos = Produto.query.filter_by(ativo=True).all()
    
    # Calcular totais
    total_produtos = len(produtos)
    total_valor = sum(p.quantidade * p.custo for p in produtos)
    criticos = len([p for p in produtos if p.quantidade <= p.estoque_minimo * 0.3])
    baixos = len([p for p in produtos if p.quantidade > p.estoque_minimo * 0.3 and p.quantidade <= p.estoque_minimo])
    
    return render_template('estoque.html',
                         produtos=produtos,
                         total_produtos=total_produtos,
                         total_valor=total_valor,
                         criticos=criticos,
                         baixos=baixos)

@app.route('/estoque/produto/novo', methods=['POST'])
@login_required
def novo_produto():
    try:
        codigo = request.form.get('codigo')
        nome = request.form.get('nome')
        categoria = request.form.get('categoria')
        custo = float(request.form.get('custo', 0))
        preco_venda = float(request.form.get('preco_venda', 0))
        quantidade = int(request.form.get('quantidade', 0))
        estoque_minimo = int(request.form.get('estoque_minimo', 0))
        estoque_maximo = int(request.form.get('estoque_maximo', 0))
        
        produto = Produto(
            codigo=codigo or f'PROD{Produto.query.count() + 1:03d}',
            nome=nome,
            categoria=categoria,
            custo=custo,
            preco_venda=preco_venda,
            quantidade=quantidade,
            estoque_minimo=estoque_minimo,
            estoque_maximo=estoque_maximo
        )
        db.session.add(produto)
        db.session.flush()
        
        # Criar movimentação inicial se houver quantidade
        if quantidade > 0:
            movimentacao = MovimentacaoEstoque(
                produto_id=produto.id,
                tipo='ENTRADA',
                quantidade=quantidade,
                valor_unitario=custo,
                valor_total=custo * quantidade,
                motivo='CADASTRO',
                observacao='Cadastro inicial',
                usuario_id=session['user_id']
            )
            db.session.add(movimentacao)
        
        db.session.commit()
        flash('Produto cadastrado com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao cadastrar produto: {str(e)}', 'danger')
    
    return redirect(url_for('estoque'))

@app.route('/estoque/movimentacao/nova', methods=['POST'])
@login_required
def nova_movimentacao():
    try:
        produto_id = int(request.form.get('produto_id'))
        tipo = request.form.get('tipo')
        quantidade = int(request.form.get('quantidade'))
        valor_unitario = float(request.form.get('valor_unitario', 0))
        motivo = request.form.get('motivo')
        observacao = request.form.get('observacao', '')
        
        produto = db.session.get(Produto, produto_id)
        if not produto:
            flash('Produto não encontrado!', 'danger')
            return redirect(url_for('estoque'))
        
        # Verificar estoque para saídas
        if tipo == 'SAIDA' and quantidade > produto.quantidade:
            flash(f'Quantidade insuficiente! Disponível: {produto.quantidade}', 'danger')
            return redirect(url_for('estoque'))
        
        # Atualizar quantidade
        if tipo == 'ENTRADA':
            produto.quantidade += quantidade
        elif tipo == 'SAIDA':
            produto.quantidade -= quantidade
        elif tipo == 'AJUSTE':
            produto.quantidade = quantidade
        
        # Criar movimentação
        movimentacao = MovimentacaoEstoque(
            produto_id=produto_id,
            tipo=tipo,
            quantidade=quantidade,
            valor_unitario=valor_unitario,
            valor_total=valor_unitario * quantidade,
            motivo=motivo,
            observacao=observacao,
            usuario_id=session['user_id']
        )
        db.session.add(movimentacao)
        db.session.commit()
        
        flash('Movimentação registrada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao registrar movimentação: {str(e)}', 'danger')
    
    return redirect(url_for('estoque'))

# ==================== ROUTES - DASHBOARD ====================

@app.route('/dashboard')
@login_required
@admin_dashboard_required
def dashboard():
    ...

    # Pegar filtros
    periodo = request.args.get('periodo', 'month')
    data_inicio = request.args.get('data_inicio')
    data_fim = request.args.get('data_fim')
    
    # Definir datas
    hoje = datetime.now().date()
    if periodo == 'today':
        data_inicio = hoje
        data_fim = hoje
    elif periodo == 'week':
        data_inicio = hoje - timedelta(days=7)
        data_fim = hoje
    elif periodo == 'month':
        data_inicio = hoje.replace(day=1)
        data_fim = hoje
    else:
        if data_inicio:
            data_inicio = datetime.strptime(data_inicio, '%Y-%m-%d').date()
        if data_fim:
            data_fim = datetime.strptime(data_fim, '%Y-%m-%d').date()
    
    # Buscar caixas no período
    caixas = Caixa.query.filter(
        Caixa.data >= data_inicio,
        Caixa.data <= data_fim
    ).all()
    
    # Calcular métricas
    metricas = calcular_metricas_dashboard(caixas)
    
    # Calcular métricas avançadas
    metricas_avancadas = calcular_metricas_avancadas(caixas)
    
    return render_template('dashboard.html',
                         metricas=metricas,
                         metricas_avancadas=metricas_avancadas,
                         caixas=caixas,
                         periodo=periodo,
                         data_inicio=data_inicio,
                         data_fim=data_fim)

# ==================== ROUTES - CONFIGURAÇÕES ====================

@app.route('/configuracoes')
@admin_required
def configuracoes():
    usuarios = Usuario.query.all()
    formas_pagamento = FormaPagamento.query.all()
    bandeiras = BandeiraCartao.query.all()
    categorias = CategoriaDespesa.query.all()
    motoboys = Motoboy.query.all()
    
    return render_template('configuracoes.html',
                         usuarios=usuarios,
                         formas_pagamento=formas_pagamento,
                         bandeiras=bandeiras,
                         categorias=categorias,
                         motoboys=motoboys)

@app.route('/configuracoes/usuario/novo', methods=['POST'])
@admin_required
def novo_usuario():
    try:
        nome = request.form.get('nome')
        senha = request.form.get('senha')
        perfil = request.form.get('perfil', 'OPERADOR')
        acesso_dashboard = 'acesso_dashboard' in request.form
        acesso_configuracoes = 'acesso_configuracoes' in request.form
        
        # Verificar se usuário já existe
        usuario_existe = Usuario.query.filter_by(nome=nome).first()
        if usuario_existe:
            flash('Já existe um usuário com este nome!', 'warning')
            return redirect(url_for('configuracoes'))
        
        usuario = Usuario(
            nome=nome,
            senha=generate_password_hash(senha),
            perfil=perfil,
            acesso_dashboard=acesso_dashboard,
            acesso_configuracoes=acesso_configuracoes
        )
        db.session.add(usuario)
        db.session.commit()
        
        flash(f'Usuário {nome} criado com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao criar usuário: {str(e)}', 'danger')
    
    return redirect(url_for('configuracoes'))

@app.route('/configuracoes/forma-pagamento/nova', methods=['POST'])
@admin_required
def nova_forma_pagamento():
    try:
        nome = request.form.get('nome')
        
        if not nome or nome.strip() == '':
            flash('Informe o nome da forma de pagamento!', 'warning')
            return redirect(url_for('configuracoes'))
        
        # Verificar se já existe
        existe = FormaPagamento.query.filter_by(nome=nome).first()
        if existe:
            flash('Esta forma de pagamento já existe!', 'warning')
            return redirect(url_for('configuracoes'))
        
        forma = FormaPagamento(nome=nome)
        db.session.add(forma)
        db.session.commit()
        
        flash(f'Forma de pagamento "{nome}" criada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao criar forma de pagamento: {str(e)}', 'danger')
    
    return redirect(url_for('configuracoes'))

@app.route('/configuracoes/bandeira/nova', methods=['POST'])
@admin_required
def nova_bandeira():
    try:
        nome = request.form.get('nome')
        
        if not nome or nome.strip() == '':
            flash('Informe o nome da bandeira!', 'warning')
            return redirect(url_for('configuracoes'))
        
        # Verificar se já existe
        existe = BandeiraCartao.query.filter_by(nome=nome).first()
        if existe:
            flash('Esta bandeira já existe!', 'warning')
            return redirect(url_for('configuracoes'))
        
        bandeira = BandeiraCartao(nome=nome)
        db.session.add(bandeira)
        db.session.commit()
        
        flash(f'Bandeira "{nome}" criada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao criar bandeira: {str(e)}', 'danger')
    
    return redirect(url_for('configuracoes'))

@app.route('/configuracoes/categoria/nova', methods=['POST'])
@admin_required
def nova_categoria():
    try:
        nome = request.form.get('nome')
        tipo = request.form.get('tipo')
        
        if not nome or nome.strip() == '':
            flash('Informe o nome da categoria!', 'warning')
            return redirect(url_for('configuracoes'))
        
        # Verificar se já existe
        existe = CategoriaDespesa.query.filter_by(nome=nome, tipo=tipo).first()
        if existe:
            flash('Esta categoria já existe!', 'warning')
            return redirect(url_for('configuracoes'))
        
        categoria = CategoriaDespesa(nome=nome, tipo=tipo)
        db.session.add(categoria)
        db.session.commit()
        
        flash(f'Categoria "{nome}" ({tipo}) criada com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao criar categoria: {str(e)}', 'danger')
    
    return redirect(url_for('configuracoes'))

@app.route('/configuracoes/motoboy/novo', methods=['POST'])
@admin_required
def novo_motoboy():
    try:
        nome = request.form.get('nome')
        taxa_padrao = float(request.form.get('taxa_padrao', 5.00))
        
        if not nome or nome.strip() == '':
            flash('Informe o nome do motoboy!', 'warning')
            return redirect(url_for('configuracoes'))
        
        # Verificar se já existe
        existe = Motoboy.query.filter_by(nome=nome).first()
        if existe:
            flash('Já existe um motoboy com este nome!', 'warning')
            return redirect(url_for('configuracoes'))
        
        motoboy = Motoboy(nome=nome, taxa_padrao=taxa_padrao)
        db.session.add(motoboy)
        db.session.commit()
        
        flash(f'Motoboy "{nome}" cadastrado com sucesso!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao cadastrar motoboy: {str(e)}', 'danger')
    
    return redirect(url_for('configuracoes'))

# ==================== ROUTES - GESTÃO DE CAIXAS (ADMIN) ====================

@app.route('/admin/caixas')
@admin_required
def admin_caixas():
    """Lista todos os caixas para administração"""
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', 'all')
    
    query = Caixa.query.order_by(Caixa.data.desc(), Caixa.hora_abertura.desc())
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter.upper())
    
    caixas = query.paginate(page=page, per_page=20, error_out=False)
    
    return render_template('admin_caixas.html', caixas=caixas, status_filter=status_filter)

@app.route('/admin/caixa/<int:caixa_id>/visualizar')
@admin_required
def admin_visualizar_caixa(caixa_id):
    """Visualizar detalhes de um caixa específico"""
    caixa = db.session.get(Caixa, caixa_id)
    if not caixa:
        flash('Caixa não encontrado!', 'danger')
        return redirect(url_for('admin_caixas'))
    
    totais = calcular_totais_fechamento(caixa)
    
    return render_template('admin_visualizar_caixa.html', caixa=caixa, totais=totais)

@app.route('/admin/caixa/<int:caixa_id>/editar', methods=['GET', 'POST'])
@admin_required
def admin_editar_caixa(caixa_id):
    """Editar um caixa (apenas admin)"""
    caixa = db.session.get(Caixa, caixa_id)
    if not caixa:
        flash('Caixa não encontrado!', 'danger')
        return redirect(url_for('admin_caixas'))
    
    if request.method == 'POST':
        try:
            caixa.saldo_inicial = float(request.form.get('saldo_inicial', caixa.saldo_inicial))
            caixa.saldo_final = float(request.form.get('saldo_final', caixa.saldo_final))
            
            db.session.commit()
            flash('Caixa atualizado com sucesso!', 'success')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar caixa: {str(e)}', 'danger')
    
    totais = calcular_totais_fechamento(caixa)
    return render_template('admin_editar_caixa.html', caixa=caixa, totais=totais)

@app.route('/admin/venda/<int:venda_id>/editar', methods=['POST'])
@admin_required
def admin_editar_venda(venda_id):
    """Editar uma venda"""
    try:
        venda = db.session.get(Venda, venda_id)
        if not venda:
            flash('Venda não encontrada!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        venda.total = float(request.form.get('total', venda.total))
        venda.observacao = request.form.get('observacao', venda.observacao)
        
        db.session.commit()
        flash('Venda atualizada com sucesso!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao atualizar venda: {str(e)}', 'danger')
    
    return redirect(url_for('admin_visualizar_caixa', caixa_id=venda.caixa_id))

@app.route('/admin/venda/<int:venda_id>/deletar', methods=['POST'])
@admin_required
def admin_deletar_venda(venda_id):
    """Deletar uma venda"""
    try:
        venda = db.session.get(Venda, venda_id)
        if not venda:
            flash('Venda não encontrada!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        caixa_id = venda.caixa_id
        
        # Deletar pagamentos relacionados
        PagamentoVenda.query.filter_by(venda_id=venda_id).delete()
        
        # Deletar venda
        db.session.delete(venda)
        db.session.commit()
        
        flash('Venda removida com sucesso!', 'success')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao remover venda: {str(e)}', 'danger')
        return redirect(url_for('admin_caixas'))

@app.route('/admin/despesa/<int:despesa_id>/deletar', methods=['POST'])
@admin_required
def admin_deletar_despesa(despesa_id):
    """Deletar uma despesa"""
    try:
        despesa = db.session.get(Despesa, despesa_id)
        if not despesa:
            flash('Despesa não encontrada!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        caixa_id = despesa.caixa_id
        
        db.session.delete(despesa)
        db.session.commit()
        
        flash('Despesa removida com sucesso!', 'success')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao remover despesa: {str(e)}', 'danger')
        return redirect(url_for('admin_caixas'))

@app.route('/admin/caixa/<int:caixa_id>/reabrir', methods=['POST'])
@admin_required
def admin_reabrir_caixa(caixa_id):
    """Reabrir um caixa fechado (apenas admin)"""
    try:
        caixa = db.session.get(Caixa, caixa_id)
        if not caixa:
            flash('Caixa não encontrado!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        if caixa.status == 'ABERTO':
            flash('Este caixa já está aberto!', 'warning')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
        
        # Reabrir caixa
        caixa.status = 'ABERTO'
        caixa.hora_fechamento = None
        
        db.session.commit()
        
        flash(f'Caixa #{caixa_id} reaberto com sucesso! Agora pode ser editado.', 'success')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao reabrir caixa: {str(e)}', 'danger')
        return redirect(url_for('admin_caixas'))

@app.route('/admin/caixa/<int:caixa_id>/fechar-forcado', methods=['POST'])
@admin_required
def admin_fechar_caixa_forcado(caixa_id):
    """Fechar um caixa aberto forçadamente (admin)"""
    try:
        caixa = db.session.get(Caixa, caixa_id)
        if not caixa:
            flash('Caixa não encontrado!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        if caixa.status == 'FECHADO':
            flash('Este caixa já está fechado!', 'warning')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
        
        # Calcular saldo final
        totais = calcular_totais_fechamento(caixa)
        caixa.saldo_final = totais['saldo_final']
        caixa.status = 'FECHADO'
        caixa.hora_fechamento = datetime.utcnow()
        
        db.session.commit()
        
        flash(f'⚠️ Caixa #{caixa_id} fechado pelo administrador! Operador: {caixa.operador.nome}', 'warning')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao fechar caixa: {str(e)}', 'danger')
        return redirect(url_for('admin_caixas'))

@app.route('/admin/caixa/<int:caixa_id>/gerar-pdf')
@admin_required
def admin_gerar_pdf_caixa(caixa_id):
    """Gerar PDF do fechamento do caixa - VERSÃO MELHORADA"""
    try:
        caixa = db.session.get(Caixa, caixa_id)
        if not caixa:
            flash('Caixa não encontrado!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        totais = calcular_totais_fechamento(caixa)
        
        # Usar ReportLab ao invés de WeasyPrint
        pdf_bytes = gerar_pdf_relatorio(caixa, totais)
        
        response = make_response(pdf_bytes)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename=caixa_{caixa_id}_{caixa.data.strftime("%d%m%Y")}_{caixa.turno}.pdf'
        
        return response
    except Exception as e:
        flash(f'Erro ao gerar PDF: {str(e)}', 'danger')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))

@app.route('/caixa/gerar-pdf-fechamento/<int:caixa_id>')
@login_required
def gerar_pdf_fechamento_caixa_id(caixa_id):
    """Gerar PDF do fechamento do caixa"""
    try:
        from flask import make_response
        
        caixa = db.session.get(Caixa, caixa_id)
        if not caixa:
            flash('Caixa não encontrado!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        totais = calcular_totais_fechamento(caixa)
        
        # Usar ReportLab (mesmo do admin)
        pdf_bytes = gerar_pdf_relatorio(caixa, totais)
        
        response = make_response(pdf_bytes)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename=caixa_{caixa_id}_{caixa.data.strftime("%d%m%Y")}_{caixa.turno}.pdf'
        
        return response
            
    except Exception as e:
        flash(f'Erro ao gerar PDF: {str(e)}', 'danger')
        return redirect(url_for('relatorios'))

# ==================== ROUTES - EDIÇÃO DETALHADA (ADMIN) ====================

@app.route('/admin/venda/<int:venda_id>/editar-detalhes', methods=['GET', 'POST'])
@admin_required
def admin_editar_venda_detalhes(venda_id):
    """Editar venda completa com pagamentos"""
    venda = db.session.get(Venda, venda_id)
    if not venda:
        flash('Venda não encontrada!', 'danger')
        return redirect(url_for('admin_caixas'))
    
    if request.method == 'POST':
        try:
            venda.tipo = request.form.get('tipo', venda.tipo)
            venda.numero = request.form.get('numero', venda.numero)
            venda.total = float(request.form.get('total', venda.total))
            venda.observacao = request.form.get('observacao', venda.observacao)
            venda.emitiu_nota = 'emitiu_nota' in request.form
            
            # Atualizar pagamentos
            PagamentoVenda.query.filter_by(venda_id=venda_id).delete()
            
            forma_ids = request.form.getlist('forma_pagamento_id[]')
            valores = request.form.getlist('valor[]')
            bandeira_ids = request.form.getlist('bandeira_id[]')
            
            for i in range(len(forma_ids)):
                if forma_ids[i] and valores[i]:
                    pagamento = PagamentoVenda(
                        venda_id=venda_id,
                        forma_pagamento_id=int(forma_ids[i]),
                        valor=float(valores[i]),
                        bandeira_id=int(bandeira_ids[i]) if bandeira_ids[i] and bandeira_ids[i] != '' else None
                    )
                    db.session.add(pagamento)
            
            db.session.commit()
            flash('Venda atualizada com sucesso!', 'success')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=venda.caixa_id))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar venda: {str(e)}', 'danger')
    
    formas_pagamento = FormaPagamento.query.all()
    bandeiras = BandeiraCartao.query.all()
    
    return render_template('admin_editar_venda_detalhes.html', 
                         venda=venda, 
                         formas_pagamento=formas_pagamento,
                         bandeiras=bandeiras)

@app.route('/admin/delivery/<int:delivery_id>/editar-detalhes', methods=['GET', 'POST'])
@admin_required
def admin_editar_delivery_detalhes(delivery_id):
    """Editar delivery completo com pagamentos"""
    delivery = db.session.get(Delivery, delivery_id)
    if not delivery:
        flash('Delivery não encontrado!', 'danger')
        return redirect(url_for('admin_caixas'))
    
    if request.method == 'POST':
        try:
            delivery.cliente = request.form.get('cliente', delivery.cliente)
            delivery.endereco = request.form.get('endereco', delivery.endereco)
            delivery.telefone = request.form.get('telefone', delivery.telefone)
            delivery.total = float(request.form.get('total', delivery.total))
            delivery.taxa_entrega = float(request.form.get('taxa_entrega', delivery.taxa_entrega))
            delivery.observacao = request.form.get('observacao', delivery.observacao)
            delivery.emitiu_nota = 'emitiu_nota' in request.form
            delivery.motoboy_id = int(request.form.get('motoboy_id')) if request.form.get('motoboy_id') else None
            
            # Atualizar pagamentos
            PagamentoDelivery.query.filter_by(delivery_id=delivery_id).delete()
            
            forma_ids = request.form.getlist('forma_pagamento_id[]')
            valores = request.form.getlist('valor[]')
            
            for i in range(len(forma_ids)):
                if forma_ids[i] and valores[i]:
                    pagamento = PagamentoDelivery(
                        delivery_id=delivery_id,
                        forma_pagamento_id=int(forma_ids[i]),
                        valor=float(valores[i])
                    )
                    db.session.add(pagamento)
            
            db.session.commit()
            flash('Delivery atualizado com sucesso!', 'success')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=delivery.caixa_id))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar delivery: {str(e)}', 'danger')
    
    formas_pagamento = FormaPagamento.query.all()
    motoboys = Motoboy.query.all()
    
    return render_template('admin_editar_delivery_detalhes.html', 
                         delivery=delivery,
                         formas_pagamento=formas_pagamento,
                         motoboys=motoboys)

@app.route('/admin/despesa/<int:despesa_id>/editar-detalhes', methods=['GET', 'POST'])
@admin_required
def admin_editar_despesa_detalhes(despesa_id):
    """Editar despesa completa"""
    despesa = db.session.get(Despesa, despesa_id)
    if not despesa:
        flash('Despesa não encontrada!', 'danger')
        return redirect(url_for('admin_caixas'))
    
    if request.method == 'POST':
        try:
            despesa.tipo = request.form.get('tipo', despesa.tipo)
            despesa.descricao = request.form.get('descricao', despesa.descricao)
            despesa.valor = float(request.form.get('valor', despesa.valor))
            despesa.categoria_id = int(request.form.get('categoria_id')) if request.form.get('categoria_id') else None
            despesa.forma_pagamento_id = int(request.form.get('forma_pagamento_id')) if request.form.get('forma_pagamento_id') else None
            
            db.session.commit()
            flash('Despesa atualizada com sucesso!', 'success')
            return redirect(url_for('admin_visualizar_caixa', caixa_id=despesa.caixa_id))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar despesa: {str(e)}', 'danger')
    
    categorias = CategoriaDespesa.query.all()
    formas_pagamento = FormaPagamento.query.all()
    
    return render_template('admin_editar_despesa_detalhes.html',
                         despesa=despesa,
                         categorias=categorias,
                         formas_pagamento=formas_pagamento)

@app.route('/admin/delivery/<int:delivery_id>/deletar', methods=['POST'])
@admin_required
def admin_deletar_delivery(delivery_id):
    """Deletar um delivery"""
    try:
        delivery = db.session.get(Delivery, delivery_id)
        if not delivery:
            flash('Delivery não encontrado!', 'danger')
            return redirect(url_for('admin_caixas'))
        
        caixa_id = delivery.caixa_id
        
        # Deletar pagamentos relacionados
        PagamentoDelivery.query.filter_by(delivery_id=delivery_id).delete()
        
        # Deletar delivery
        db.session.delete(delivery)
        db.session.commit()
        
        flash('Delivery removido com sucesso!', 'success')
        return redirect(url_for('admin_visualizar_caixa', caixa_id=caixa_id))
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao remover delivery: {str(e)}', 'danger')
        return redirect(url_for('admin_caixas'))

# ==================== ROUTES - RELATÓRIOS ====================

@app.route('/relatorios')
@login_required
def relatorios():
    """Página principal de relatórios"""
    return render_template('relatorios.html')

@app.route('/relatorios/diario', methods=['GET', 'POST'])
@login_required
def relatorio_diario():
    """Relatório consolidado do dia"""
    if request.method == 'POST':
        data = request.form.get('data')
        data_obj = datetime.strptime(data, '%Y-%m-%d').date()
    else:
        data_obj = datetime.now().date()
        data = data_obj.strftime('%Y-%m-%d')
    
    # Buscar todos os caixas do dia
    caixas_dia = Caixa.query.filter_by(data=data_obj).all()
    
    # Consolidar dados
    relatorio = {
        'data': data_obj,
        'total_caixas': len(caixas_dia),
        'caixas_abertos': sum(1 for c in caixas_dia if c.status == 'ABERTO'),
        'caixas_fechados': sum(1 for c in caixas_dia if c.status == 'FECHADO'),
        'total_vendas': 0,
        'total_despesas': 0,
        'total_sangrias': 0,
        'saldo_dia': 0,
        'turnos': {}
    }
    
    for caixa in caixas_dia:
        totais = calcular_totais_fechamento(caixa)
        relatorio['total_vendas'] += totais['total_vendas']
        relatorio['total_despesas'] += totais['despesas']
        relatorio['total_sangrias'] += sum(s.valor for s in caixa.sangrias)
        
        relatorio['turnos'][caixa.turno] = {
            'caixa': caixa,
            'totais': totais,
            'status': caixa.status
        }
    
    relatorio['saldo_dia'] = relatorio['total_vendas'] - relatorio['total_despesas'] - relatorio['total_sangrias']
    
    return render_template('relatorio_diario.html', relatorio=relatorio, data=data)

@app.route('/relatorios/turno/<int:caixa_id>')
@login_required
def relatorio_turno(caixa_id):
    """Relatório detalhado de um turno específico"""
    caixa = db.session.get(Caixa, caixa_id)
    if not caixa:
        flash('Caixa não encontrado!', 'danger')
        return redirect(url_for('relatorios'))
    
    totais = calcular_totais_fechamento(caixa)
    
    return render_template('relatorio_turno.html', caixa=caixa, totais=totais)

# ==================== ROUTES - FECHAR CAIXA ====================

@app.route('/fechar-caixa')
@login_required
def fechar_caixa():
    caixa = db.session.get(Caixa, session['caixa_id'])
    
    # Calcular todos os totais
    totais = calcular_totais_fechamento(caixa)
    
    return render_template('fechar_caixa.html', caixa=caixa, totais=totais)

@app.route('/fechar-caixa/confirmar', methods=['POST'])
@login_required
def confirmar_fechamento():
    try:
        caixa = db.session.get(Caixa, session['caixa_id'])
        
        # Calcular saldo final
        totais = calcular_totais_fechamento(caixa)
        caixa.saldo_final = totais['saldo_final']
        caixa.status = 'FECHADO'
        caixa.hora_fechamento = datetime.utcnow()
        
        db.session.commit()
        
        # Limpar sessão
        session.clear()
        
        flash('Caixa fechado com sucesso!', 'success')
        return redirect(url_for('login'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'Erro ao fechar caixa: {str(e)}', 'danger')
        return redirect(url_for('fechar_caixa'))

# ==================== HELPER FUNCTIONS ====================

def calcular_totais_caixa(caixa):
    """Calcula todos os totais do caixa"""
    totais = {
        'vendas_loja': 0,
        'vendas_delivery': 0,
        'total_vendas': 0,
        'dinheiro': 0,
        'credito': 0,
        'debito': 0,
        'pix': 0,
        'online': 0,
        'notas_fiscais': 0,
        'despesas': 0,
        'sangrias': 0,
        'saldo_atual': caixa.saldo_inicial
    }
    
    # Vendas
    for venda in caixa.vendas:
        totais['vendas_loja'] += venda.total
        if venda.emitiu_nota:
            totais['notas_fiscais'] += venda.total
        
        for pagamento in venda.pagamentos:
            forma = pagamento.forma_pagamento.nome.upper()
            if 'DINHEIRO' in forma:
                totais['dinheiro'] += pagamento.valor
            elif 'CRÉDITO' in forma or 'CREDITO' in forma:
                totais['credito'] += pagamento.valor
            elif 'DÉBITO' in forma or 'DEBITO' in forma:
                totais['debito'] += pagamento.valor
            elif 'PIX' in forma:
                totais['pix'] += pagamento.valor
            elif 'ONLINE' in forma:
                totais['online'] += pagamento.valor
    
    # Delivery
    for delivery in caixa.deliveries:
        totais['vendas_delivery'] += delivery.total + delivery.taxa_entrega
        if delivery.emitiu_nota:
            totais['notas_fiscais'] += delivery.total + delivery.taxa_entrega
        
        for pagamento in delivery.pagamentos:
            forma = pagamento.forma_pagamento.nome.upper()
            if 'DINHEIRO' in forma:
                totais['dinheiro'] += pagamento.valor
            elif 'CRÉDITO' in forma or 'CREDITO' in forma:
                totais['credito'] += pagamento.valor
            elif 'DÉBITO' in forma or 'DEBITO' in forma:
                totais['debito'] += pagamento.valor
            elif 'PIX' in forma:
                totais['pix'] += pagamento.valor
            elif 'ONLINE' in forma:
                totais['online'] += pagamento.valor
    
    # Despesas
    for despesa in caixa.despesas:
        totais['despesas'] += despesa.valor
    
    # Sangrias
    for sangria in caixa.sangrias:
        totais['sangrias'] += sangria.valor
    
    totais['total_vendas'] = totais['vendas_loja'] + totais['vendas_delivery']
    totais['saldo_atual'] = caixa.saldo_inicial + totais['total_vendas'] - totais['despesas'] - totais['sangrias']
    
    return totais

def calcular_totais_delivery(caixa):
    """Calcula totais específicos do delivery"""
    totais = {
        'total_delivery': 0,
        'total_taxas': 0,
        'quantidade_pedidos': 0,
        'motoboys': {}
    }
    
    for delivery in caixa.deliveries:
        totais['total_delivery'] += delivery.total + delivery.taxa_entrega
        totais['total_taxas'] += delivery.taxa_entrega
        totais['quantidade_pedidos'] += 1
        
        if delivery.motoboy:
            nome = delivery.motoboy.nome
            if nome not in totais['motoboys']:
                totais['motoboys'][nome] = 0
            totais['motoboys'][nome] += delivery.taxa_entrega
    
    return totais

def calcular_totais_fechamento(caixa):
    """Calcula todos os totais para fechamento"""
    totais = calcular_totais_caixa(caixa)
    
    # Adicionar informações extras para fechamento
    totais['despesas_fixas'] = sum(d.valor for d in caixa.despesas if d.tipo == 'FIXA')
    totais['despesas_variaveis'] = sum(d.valor for d in caixa.despesas if d.tipo == 'VARIAVEL')
    totais['despesas_saidas'] = sum(d.valor for d in caixa.despesas if d.tipo == 'SAIDA')
    totais['saldo_final'] = totais['saldo_atual']
    
    return totais

def calcular_metricas_dashboard(caixas):
    """Calcula métricas para o dashboard"""
    metricas = {
        'total_receitas': 0,
        'total_despesas': 0,
        'saldo_liquido': 0,
        'ticket_medio': 0,
        'total_transacoes': 0,
        'formas_pagamento': {},
        'tipos_venda': {'MESA': 0, 'BALCAO': 0, 'DELIVERY': 0},
        'despesas_categoria': {}
    }
    
    for caixa in caixas:
        totais = calcular_totais_caixa(caixa)
        metricas['total_receitas'] += totais['total_vendas']
        metricas['total_despesas'] += totais['despesas']
        
        # Formas de pagamento
        metricas['formas_pagamento']['Dinheiro'] = metricas['formas_pagamento'].get('Dinheiro', 0) + totais['dinheiro']
        metricas['formas_pagamento']['Crédito'] = metricas['formas_pagamento'].get('Crédito', 0) + totais['credito']
        metricas['formas_pagamento']['Débito'] = metricas['formas_pagamento'].get('Débito', 0) + totais['debito']
        metricas['formas_pagamento']['PIX'] = metricas['formas_pagamento'].get('PIX', 0) + totais['pix']
        metricas['formas_pagamento']['Online'] = metricas['formas_pagamento'].get('Online', 0) + totais['online']
        
        # Tipos de venda
        for venda in caixa.vendas:
            metricas['tipos_venda'][venda.tipo] += venda.total
            metricas['total_transacoes'] += 1
        
        for delivery in caixa.deliveries:
            metricas['tipos_venda']['DELIVERY'] += delivery.total + delivery.taxa_entrega
            metricas['total_transacoes'] += 1
        
        # Despesas por categoria
        for despesa in caixa.despesas:
            if despesa.categoria:
                cat = despesa.categoria.nome
                metricas['despesas_categoria'][cat] = metricas['despesas_categoria'].get(cat, 0) + despesa.valor
    
    metricas['saldo_liquido'] = metricas['total_receitas'] - metricas['total_despesas']
    metricas['ticket_medio'] = metricas['total_receitas'] / metricas['total_transacoes'] if metricas['total_transacoes'] > 0 else 0
    
    return metricas

def calcular_metricas_avancadas(caixas):
    """Calcula métricas avançadas para dashboard"""
    metricas = {
        'vendas_por_turno': {'MANHÃ': 0, 'TARDE': 0, 'NOITE': 0},
        'transacoes_por_turno': {'MANHÃ': 0, 'TARDE': 0, 'NOITE': 0},
        'motoboys_taxas': {},
        'despesas_por_tipo': {'FIXA': 0, 'VARIAVEL': 0, 'SAIDA': 0},
        'contas_assinadas': 0,
        'total_sangrias': 0,
        'margem_lucro': 0,
        'custo_operacional': 0,
        'lucratividade': 0,
        'vendas_por_dia': {},
        'melhor_dia': {'dia': '-', 'valor': 0},
        'pior_dia': {'dia': '-', 'valor': 999999},
        'total_notas_fiscais': 0,
        'percentual_notas': 0,
        'ticket_medio_mesa': 0,
        'ticket_medio_delivery': 0,
        'total_produtos_vendidos': 0
    }
    
    total_vendas_mesa = 0
    count_vendas_mesa = 0
    total_vendas_delivery = 0
    count_vendas_delivery = 0
    
    for caixa in caixas:
        turno = caixa.turno
        dia_str = caixa.data.strftime('%d/%m')
        
        # Inicializar dia se não existe
        if dia_str not in metricas['vendas_por_dia']:
            metricas['vendas_por_dia'][dia_str] = 0
        
        # Vendas por turno
        for venda in caixa.vendas:
            metricas['vendas_por_turno'][turno] += venda.total
            metricas['transacoes_por_turno'][turno] += 1
            metricas['vendas_por_dia'][dia_str] += venda.total
            
            if venda.emitiu_nota:
                metricas['total_notas_fiscais'] += venda.total
            
            # Ticket médio mesa
            total_vendas_mesa += venda.total
            count_vendas_mesa += 1
            
            # Contar contas assinadas
            for pagamento in venda.pagamentos:
                if 'ASSINADA' in pagamento.forma_pagamento.nome.upper() or 'CONTA' in pagamento.forma_pagamento.nome.upper():
                    metricas['contas_assinadas'] += pagamento.valor
        
        # Delivery
        for delivery in caixa.deliveries:
            total = delivery.total + delivery.taxa_entrega
            metricas['vendas_por_turno'][turno] += total
            metricas['transacoes_por_turno'][turno] += 1
            metricas['vendas_por_dia'][dia_str] += total
            
            if delivery.emitiu_nota:
                metricas['total_notas_fiscais'] += total
            
            # Ticket médio delivery
            total_vendas_delivery += total
            count_vendas_delivery += 1
            
            # Taxas por motoboy
            if delivery.motoboy:
                nome = delivery.motoboy.nome
                if nome not in metricas['motoboys_taxas']:
                    metricas['motoboys_taxas'][nome] = {'total': 0, 'quantidade': 0}
                metricas['motoboys_taxas'][nome]['total'] += delivery.taxa_entrega
                metricas['motoboys_taxas'][nome]['quantidade'] += 1
            
            # Contar contas assinadas em delivery
            for pagamento in delivery.pagamentos:
                if 'ASSINADA' in pagamento.forma_pagamento.nome.upper() or 'CONTA' in pagamento.forma_pagamento.nome.upper():
                    metricas['contas_assinadas'] += pagamento.valor
        
        # Despesas por tipo
        for despesa in caixa.despesas:
            metricas['despesas_por_tipo'][despesa.tipo] += despesa.valor
        
        # Sangrias
        for sangria in caixa.sangrias:
            metricas['total_sangrias'] += sangria.valor
    
    # Calcular melhor e pior dia
    for dia, valor in metricas['vendas_por_dia'].items():
        if valor > metricas['melhor_dia']['valor']:
            metricas['melhor_dia'] = {'dia': dia, 'valor': valor}
        if valor < metricas['pior_dia']['valor'] and valor > 0:
            metricas['pior_dia'] = {'dia': dia, 'valor': valor}
    
    # Calcular tickets médios
    metricas['ticket_medio_mesa'] = total_vendas_mesa / count_vendas_mesa if count_vendas_mesa > 0 else 0
    metricas['ticket_medio_delivery'] = total_vendas_delivery / count_vendas_delivery if count_vendas_delivery > 0 else 0
    
    # Calcular métricas financeiras
    total_receitas = sum(metricas['vendas_por_turno'].values())
    total_despesas = sum(metricas['despesas_por_tipo'].values())
    
    metricas['custo_operacional'] = total_despesas
    metricas['margem_lucro'] = ((total_receitas - total_despesas) / total_receitas * 100) if total_receitas > 0 else 0
    metricas['lucratividade'] = total_receitas - total_despesas
    metricas['percentual_notas'] = (metricas['total_notas_fiscais'] / total_receitas * 100) if total_receitas > 0 else 0
    
    return metricas

# ==================== INITIALIZE DATABASE ====================

def init_db():
    """Inicializa o banco de dados com dados padrão"""
    with app.app_context():
        db.create_all()
        
        # Verificar se já existem dados
        if Usuario.query.first():
            return
        
        # Criar usuário admin
        admin = Usuario(
            nome='admin',
            senha=generate_password_hash('123'),
            perfil='ADMIN',
            acesso_dashboard=True,
            acesso_configuracoes=True
        )
        db.session.add(admin)
        
        # Criar formas de pagamento padrão
        formas = ['Dinheiro', 'Crédito', 'Débito', 'PIX', 'PG Online', 'Conta Assinada', 'Vale Refeição']
        for forma in formas:
            db.session.add(FormaPagamento(nome=forma))
        
        # Criar bandeiras padrão
        bandeiras = ['Visa', 'Mastercard', 'Elo', 'American Express']
        for bandeira in bandeiras:
            db.session.add(BandeiraCartao(nome=bandeira))
        
        # Criar categorias padrão
        categorias = [
            ('Aluguel', 'FIXA'),
            ('Água', 'FIXA'),
            ('Luz', 'FIXA'),
            ('Internet', 'FIXA'),
            ('Produtos', 'VARIAVEL'),
            ('Manutenção', 'VARIAVEL'),
            ('Passagem', 'SAIDA'),
            ('Taxa', 'SAIDA')
        ]
        for nome, tipo in categorias:
            db.session.add(CategoriaDespesa(nome=nome, tipo=tipo))
        
        # Criar motoboys padrão
        motoboys = ['João', 'Maria', 'Pedro']
        for nome in motoboys:
            db.session.add(Motoboy(nome=nome, taxa_padrao=5.00))
        
        db.session.commit()
        print("✅ Banco de dados inicializado com sucesso!")

# ==================== RUN ====================

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
