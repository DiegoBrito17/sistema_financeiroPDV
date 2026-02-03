"""
Gerador de PDF Simples - Alternativa ao WeasyPrint
Usa reportlab que funciona em Windows sem dependências externas
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.pdfgen import canvas
from datetime import datetime
import io

class GeradorPDFCaixa:
    """Gera PDF profissional do fechamento de caixa"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.criar_estilos_customizados()
    
    def criar_estilos_customizados(self):
        """Cria estilos personalizados"""
        self.styles.add(ParagraphStyle(
            name='TituloCustom',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#2c3e50'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='SubtituloCustom',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#34495e'),
            spaceAfter=12,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='NormalCustom',
            parent=self.styles['Normal'],
            fontSize=10,
            fontName='Helvetica'
        ))
    
    def gerar_pdf_caixa(self, caixa, totais):
        """Gera o PDF do fechamento"""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm)
        elementos = []
        
        # CABEÇALHO
        titulo = Paragraph(
            '💰 RELATÓRIO DE FECHAMENTO DE CAIXA',
            self.styles['TituloCustom']
        )
        elementos.append(titulo)
        elementos.append(Spacer(1, 0.5*cm))
        
        subtitulo = Paragraph(
            f'Sistema de Gestão de Caixa v3.0 - {datetime.now().strftime("%d/%m/%Y %H:%M")}',
            self.styles['Normal']
        )
        elementos.append(subtitulo)
        elementos.append(Spacer(1, 1*cm))
        
        # INFORMAÇÕES GERAIS
        elementos.append(Paragraph('📋 INFORMAÇÕES GERAIS', self.styles['SubtituloCustom']))
        
        dados_gerais = [
            ['Data:', caixa.data.strftime('%d/%m/%Y'), 'Turno:', caixa.turno],
            ['Operador:', caixa.operador.nome, 'Caixa Nº:', str(caixa.id)],
            ['Abertura:', caixa.hora_abertura.strftime('%H:%M:%S'), 
             'Fechamento:', caixa.hora_fechamento.strftime('%H:%M:%S') if caixa.hora_fechamento else '-'],
            ['Status:', caixa.status, 'Saldo Inicial:', f"R$ {caixa.saldo_inicial:.2f}"]
        ]
        
        tabela_gerais = Table(dados_gerais, colWidths=[4*cm, 6*cm, 4*cm, 6*cm])
        tabela_gerais.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ecf0f1')),
            ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#ecf0f1')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 8),
        ]))
        elementos.append(tabela_gerais)
        elementos.append(Spacer(1, 1*cm))
        
        # VENDAS
        elementos.append(Paragraph(f'💰 VENDAS ({len(caixa.vendas)})', self.styles['SubtituloCustom']))
        
        dados_vendas = [['Tipo', 'Nº', 'Valor', 'Nota Fiscal']]
        for venda in caixa.vendas:
            dados_vendas.append([
                venda.tipo,
                str(venda.numero),
                f"R$ {venda.total:.2f}",
                '✓ Sim' if venda.emitiu_nota else '✗ Não'
            ])
        dados_vendas.append(['TOTAL', '', f"R$ {totais['vendas_loja']:.2f}", ''])
        
        tabela_vendas = Table(dados_vendas, colWidths=[4*cm, 3*cm, 4*cm, 4*cm])
        tabela_vendas.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498db')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#2ecc71')),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elementos.append(tabela_vendas)
        elementos.append(Spacer(1, 0.8*cm))
        
        # DELIVERY
        if caixa.deliveries:
            elementos.append(Paragraph(f'🏍️ DELIVERY ({len(caixa.deliveries)})', self.styles['SubtituloCustom']))
            
            dados_delivery = [['Cliente', 'Pedido', 'Taxa', 'Total']]
            for delivery in caixa.deliveries:
                dados_delivery.append([
                    delivery.cliente,
                    f"R$ {delivery.total:.2f}",
                    f"R$ {delivery.taxa_entrega:.2f}",
                    f"R$ {(delivery.total + delivery.taxa_entrega):.2f}"
                ])
            dados_delivery.append(['TOTAL', '', '', f"R$ {totais['vendas_delivery']:.2f}"])
            
            tabela_delivery = Table(dados_delivery, colWidths=[6*cm, 3*cm, 3*cm, 3*cm])
            tabela_delivery.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#9b59b6')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#2ecc71')),
                ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]))
            elementos.append(tabela_delivery)
            elementos.append(Spacer(1, 0.8*cm))
        
        # DESPESAS
        if caixa.despesas:
            elementos.append(Paragraph(f'📉 DESPESAS ({len(caixa.despesas)})', self.styles['SubtituloCustom']))
            
            dados_despesas = [['Tipo', 'Descrição', 'Valor']]
            for despesa in caixa.despesas:
                dados_despesas.append([
                    despesa.tipo,
                    despesa.descricao[:30],
                    f"R$ {despesa.valor:.2f}"
                ])
            dados_despesas.append(['TOTAL', '', f"R$ {totais['despesas']:.2f}"])
            
            tabela_despesas = Table(dados_despesas, colWidths=[4*cm, 8*cm, 4*cm])
            tabela_despesas.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#c0392b')),
                ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('PADDING', (0, 0), (-1, -1), 6),
            ]))
            elementos.append(tabela_despesas)
            elementos.append(Spacer(1, 0.8*cm))
        
        # RESUMO FINAL
        elementos.append(PageBreak())
        elementos.append(Paragraph('📊 RESUMO FINANCEIRO', self.styles['SubtituloCustom']))
        
        dados_resumo = [
            ['Descrição', 'Valor'],
            ['Saldo Inicial', f"R$ {caixa.saldo_inicial:.2f}"],
            ['+ Total Vendas', f"R$ {totais['total_vendas']:.2f}"],
            ['- Total Despesas', f"R$ {totais['despesas']:.2f}"],
            ['- Sangrias', f"R$ {totais['sangrias']:.2f}"],
            ['= SALDO FINAL', f"R$ {totais['saldo_final']:.2f}"]
        ]
        
        tabela_resumo = Table(dados_resumo, colWidths=[12*cm, 6*cm])
        tabela_resumo.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#27ae60')),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.white),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, -1), (-1, -1), 14),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('PADDING', (0, 0), (-1, -1), 10),
        ]))
        elementos.append(tabela_resumo)
        elementos.append(Spacer(1, 2*cm))
        
        # ASSINATURAS
        elementos.append(Spacer(1, 2*cm))
        assinaturas_texto = '''
        <para align=center>
        ___________________________ &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; ___________________________<br/>
        <b>Operador de Caixa</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; <b>Gerente/Supervisor</b><br/>
        {operador} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; Conferência
        </para>
        '''.format(operador=caixa.operador.nome)
        elementos.append(Paragraph(assinaturas_texto, self.styles['Normal']))
        
        # Gerar PDF
        doc.build(elementos)
        pdf = buffer.getvalue()
        buffer.close()
        
        return pdf

# Função auxiliar para uso no Flask
def gerar_pdf_relatorio(caixa, totais):
    """Função auxiliar para gerar PDF"""
    gerador = GeradorPDFCaixa()
    return gerador.gerar_pdf_caixa(caixa, totais)
