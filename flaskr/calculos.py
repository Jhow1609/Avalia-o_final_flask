import math
from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

bp = Blueprint('calculos', __name__, url_prefix='/calculos')

TABELA_IRPF = [
    {'faixa': 'Até R$ 2.428,80', 'limite_inf': 0.00, 'limite_sup': 2428.80, 'aliquota': 0.0, 'aliquota_txt': 'Isento', 'deducao': 0.00, 'deducao_txt': 'Zero'},
    {'faixa': 'De R$ 2.428,81 até R$ 2.826,65', 'limite_inf': 2428.81, 'limite_sup': 2826.65, 'aliquota': 0.075, 'aliquota_txt': '7,5%', 'deducao': 182.16, 'deducao_txt': 'R$ 182,16'},
    {'faixa': 'De R$ 2.826,66 até R$ 3.751,05', 'limite_inf': 2826.66, 'limite_sup': 3751.05, 'aliquota': 0.15, 'aliquota_txt': '15%', 'deducao': 394.16, 'deducao_txt': 'R$ 394,16'},
    {'faixa': 'De R$ 3.751,06 até R$ 4.664,68', 'limite_inf': 3751.06, 'limite_sup': 4664.68, 'aliquota': 0.225, 'aliquota_txt': '22,5%', 'deducao': 675.49, 'deducao_txt': 'R$ 675,49'},
    {'faixa': 'Acima de R$ 4.664,68', 'limite_inf': 4664.69, 'limite_sup': None, 'aliquota': 0.275, 'aliquota_txt': '27,5%', 'deducao': 908.73, 'deducao_txt': 'R$ 908,73'},
]


def calcular_irpf(base_calculo: float) -> dict:
    """Calcula a alíquota, dedução e imposto devido conforme a tabela vigente informada."""
    faixa_aplicada = TABELA_IRPF[-1]
    for item in TABELA_IRPF:
        if item['limite_sup'] is None or base_calculo <= item['limite_sup']:
            faixa_aplicada = item
            break

    aliquota = faixa_aplicada['aliquota']
    deducao = faixa_aplicada['deducao']
    desconto = max(0.0, round((base_calculo * aliquota) - deducao, 2))
    salario_liquido = round(base_calculo - desconto, 2)

    return {
        'base_calculo': base_calculo,
        'faixa_descricao': faixa_aplicada['faixa'],
        'aliquota_percentual': round(aliquota * 100, 1),
        'aliquota_txt': faixa_aplicada['aliquota_txt'],
        'deducao': deducao,
        'desconto': desconto,
        'salario_liquido': salario_liquido
    }


TABELA_INSS = (
    (1518.00, 0.075),
    (2793.88, 0.09),
    (4190.83, 0.12),
    (8157.41, 0.14),
)


def calcular_inss(base_calculo: float) -> float:
    """Calcula a contribuição progressiva ao INSS usando as faixas cadastradas."""
    contribuicao = 0.0
    limite_anterior = 0.0
    for limite, aliquota in TABELA_INSS:
        faixa = min(base_calculo, limite) - limite_anterior
        if faixa > 0:
            contribuicao += faixa * aliquota
        if base_calculo <= limite:
            break
        limite_anterior = limite
    return round(contribuicao, 2)


def calcular_decimo_terceiro(
    salario_base: float,
    meses_trabalhados: int,
    modelo: str,
) -> dict:
    """Calcula a parcela escolhida do 13º salário proporcional."""
    meses = max(1, min(12, meses_trabalhados))
    valor_bruto = round((salario_base / 12) * meses, 2)
    primeira_parcela = round(valor_bruto / 2, 2)
    base_irrf = max(0.0, valor_bruto - calcular_inss(valor_bruto))
    desconto_inss = calcular_inss(valor_bruto)
    desconto_irrf = calcular_irpf(base_irrf)['desconto']
    segunda_parcela = round(max(0.0, valor_bruto - primeira_parcela - desconto_inss - desconto_irrf), 2)
    parcela_unica = round(max(0.0, valor_bruto - desconto_inss - desconto_irrf), 2)

    valores_modelos = {
        'primeira': primeira_parcela,
        'segunda': segunda_parcela,
        'unica': parcela_unica,
    }
    if modelo not in valores_modelos:
        raise ValueError('Modelo de parcela do 13º inválido.')

    return {
        'salario_base': salario_base,
        'meses_trabalhados': meses,
        'valor_bruto': valor_bruto,
        'desconto_inss': desconto_inss,
        'desconto_irrf': desconto_irrf,
        'primeira_parcela': primeira_parcela,
        'segunda_parcela': segunda_parcela,
        'parcela_unica': parcela_unica,
        'modelo': modelo,
        'valor_a_receber': valores_modelos[modelo],
    }


MOTIVOS_RESCISAO = {
    'sem_justa_causa': 'Sem justa causa',
    'pedido_demissao': 'Pedido de demissão',
    'justa_causa': 'Justa causa',
    'acordo_mutuo': 'Acordo mútuo',
}


def calcular_rescisao(
    salario_base: float,
    meses_trabalhados: int,
    motivo: str,
    ferias_vencidas_periodos: int,
    tempo_trabalhado_meses: int,
) -> dict:
    """Calcula uma estimativa simples das verbas rescisórias e dos depósitos de FGTS."""
    meses = max(1, min(12, meses_trabalhados))
    decimo_terceiro = round((salario_base / 12) * meses, 2)
    ferias_proporcionais = round((salario_base / 12) * meses, 2)
    ferias_vencidas = round(salario_base * max(0, ferias_vencidas_periodos), 2)
    terco_constitucional = round((ferias_proporcionais + ferias_vencidas) / 3, 2)
    saldo_salario = round(salario_base, 2)
    fgts_salarios = round(salario_base * 0.08 * tempo_trabalhado_meses, 2)
    fgts_decimo_terceiro = round((salario_base * tempo_trabalhado_meses / 12) * 0.08, 2)
    saldo_fgts = round(fgts_salarios + fgts_decimo_terceiro, 2)

    percentual_multa_fgts = 0.40 if motivo == 'sem_justa_causa' else 0.20 if motivo == 'acordo_mutuo' else 0.0
    multa_fgts = round(saldo_fgts * percentual_multa_fgts, 2)
    total_estimado = round(
        saldo_salario
        + decimo_terceiro
        + ferias_proporcionais
        + ferias_vencidas
        + terco_constitucional
        + saldo_fgts
        + multa_fgts,
        2,
    )

    return {
        'salario_base': salario_base,
        'meses_trabalhados': meses,
        'motivo': motivo,
        'motivo_descricao': MOTIVOS_RESCISAO.get(motivo, MOTIVOS_RESCISAO['sem_justa_causa']),
        'ferias_vencidas_periodos': max(0, ferias_vencidas_periodos),
        'tempo_trabalhado_meses': tempo_trabalhado_meses,
        'decimo_terceiro': decimo_terceiro,
        'ferias_proporcionais': ferias_proporcionais,
        'ferias_vencidas': ferias_vencidas,
        'terco_constitucional': terco_constitucional,
        'saldo_salario': saldo_salario,
        'fgts_salarios': fgts_salarios,
        'fgts_decimo_terceiro': fgts_decimo_terceiro,
        'saldo_fgts': saldo_fgts,
        'percentual_multa_fgts': percentual_multa_fgts * 100,
        'multa_fgts': multa_fgts,
        'total_estimado': total_estimado
    }


@bp.route('/api/irpf', methods=('POST',))
def api_calcular_irpf():
    """Endpoint JSON para cálculo em tempo real conforme digitação do cliente cadastrado."""
    if g.user is None:
        return jsonify({'erro': 'Acesso não autorizado. Faça login.'}), 401

    dados = request.get_json(silent=True) or {}
    try:
        valor_raw = str(dados.get('base_calculo', '')).replace(',', '.').strip()
        base_calculo = float(valor_raw)
        if not math.isfinite(base_calculo) or base_calculo < 0:
            return jsonify({'erro': 'Informe um valor válido maior ou igual a zero.'}), 400
    except ValueError:
        return jsonify({'erro': 'Valor numérico inválido.'}), 400

    resultado = calcular_irpf(base_calculo)
    return jsonify(resultado), 200


@bp.route('/<pagina>', methods=('GET', 'POST'))
def painel(pagina):
    if g.user is None:
        flash('Faça login para acessar a calculadora de Imposto de Renda.', 'warning')
        return redirect(url_for('auth.login'))

    paginas_validas = {'irpf', '13-salario', 'rescisao'}
    if pagina not in paginas_validas:
        return redirect(url_for('calculos.painel', pagina='irpf'))

    resultado_irpf = None
    resultado_13 = None
    resultado_recisao = None
    modelo_13_selecionado = 'primeira'

    if request.method == 'POST':
        tipo_calculo = request.form.get('tipo_calculo')

        if tipo_calculo == 'irpf':
            try:
                base = float(request.form.get('base_calculo', '').replace(',', '.'))
                if not math.isfinite(base) or base < 0:
                    flash('A base de cálculo deve ser um valor válido e não negativo.', 'danger')
                else:
                    resultado_irpf = calcular_irpf(base)
            except ValueError:
                flash('Informe um valor numérico válido para a base de cálculo.', 'danger')

        elif tipo_calculo == 'decimo_terceiro':
            try:
                salario_base = float(request.form.get('salario_base', '').replace(',', '.'))
                meses = int(request.form.get('meses_trabalhados', ''))
                modelo_13_selecionado = request.form.get('modelo_13', 'primeira')
                if not math.isfinite(salario_base) or salario_base < 0:
                    flash('O salário base deve ser um valor válido e não negativo.', 'danger')
                elif not 1 <= meses <= 12:
                    flash('Os meses trabalhados devem estar entre 1 e 12.', 'danger')
                elif modelo_13_selecionado not in {'primeira', 'segunda', 'unica'}:
                    flash('Selecione um modelo válido para o cálculo do 13º salário.', 'danger')
                else:
                    resultado_13 = calcular_decimo_terceiro(
                        salario_base,
                        meses,
                        modelo_13_selecionado,
                    )
            except ValueError:
                flash('Informe valores numéricos válidos para salário base e meses.', 'danger')

        elif tipo_calculo == 'rescisao':
            try:
                salario_base = float(request.form.get('salario_base_recisao', '').replace(',', '.'))
                meses = int(request.form.get('meses_trabalhados_recisao', ''))
                motivo = request.form.get('motivo_rescisao', 'sem_justa_causa')
                ferias_vencidas_periodos = int(request.form.get('ferias_vencidas_periodos', '0'))
                tempo_trabalhado_meses = int(request.form.get('tempo_trabalhado_meses', ''))
                if not math.isfinite(salario_base) or salario_base < 0:
                    flash('O salário base deve ser um valor válido e não negativo.', 'danger')
                elif not 1 <= meses <= 12:
                    flash('Os meses trabalhados devem estar entre 1 e 12.', 'danger')
                elif motivo not in MOTIVOS_RESCISAO:
                    flash('Selecione um motivo de desligamento válido.', 'danger')
                elif ferias_vencidas_periodos < 0:
                    flash('A quantidade de períodos de férias vencidas não pode ser negativa.', 'danger')
                elif tempo_trabalhado_meses < 1:
                    flash('O tempo trabalhado deve ser de pelo menos um mês.', 'danger')
                else:
                    resultado_recisao = calcular_rescisao(
                        salario_base,
                        meses,
                        motivo,
                        ferias_vencidas_periodos,
                        tempo_trabalhado_meses,
                    )
            except ValueError:
                flash('Informe salário base, meses e tempo trabalhado em valores válidos.', 'danger')

    return render_template(
        'calculos/index.html',
        pagina=pagina,
        tabela_irpf=TABELA_IRPF,
        resultado_irpf=resultado_irpf,
        resultado_13=resultado_13,
        modelo_13_selecionado=modelo_13_selecionado,
        resultado_recisao=resultado_recisao,
    )


@bp.route('/', methods=('GET',))
def inicio():
    return redirect(url_for('calculos.painel', pagina='irpf'))


@bp.route('/painel', methods=('GET',))
def painel_legado():
    return redirect(url_for('calculos.painel', pagina='irpf'))
