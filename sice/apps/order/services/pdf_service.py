import os
from io import BytesIO
from django.conf import settings
from django.http import HttpResponse
from django.core.exceptions import ObjectDoesNotExist
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.units import inch
from datetime import datetime
from decimal import Decimal

class OrderPDFService:
    """Servicio para generar PDF de órdenes"""
    
    @staticmethod
    def generate_order_pdf(order):
        """
        Genera un PDF para una orden específica SIN DIRECCIÓN
        """
        try:
            print(f"📄 Iniciando generación de PDF para orden: {order.order_uuid}")
            
            # Validar que la orden tenga los datos necesarios
            if not order:
                raise ValueError("La orden no puede ser None")
            
            # Crear buffer para el PDF
            buffer = BytesIO()
            
            # Crear documento
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=54,
                leftMargin=54,
                topMargin=54,
                bottomMargin=54
            )
            
            # Contenedor para elementos del PDF
            elements = []
            
            # Estilos
            styles = getSampleStyleSheet()

            theme = {
                'primary': colors.HexColor('#1f3b63'),
                'accent': colors.HexColor('#0d6efd'),
                'muted': colors.HexColor('#7f8c8d'),
                'light_bg': colors.HexColor('#f4f6fb'),
                'border': colors.HexColor('#d9dee4')
            }

            def format_currency(value):
                if value in (None, ''):
                    amount = Decimal('0')
                elif isinstance(value, Decimal):
                    amount = value
                else:
                    try:
                        amount = Decimal(str(value))
                    except Exception:
                        amount = Decimal('0')
                return f"${amount:,.2f}"
            
            # 1. CABECERA CORPORATIVA
            title_style = ParagraphStyle(
                'BrandTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=2,
                alignment=0,
                textColor=theme['primary'],
                fontName='Helvetica-Bold'
            )

            subtitle_style = ParagraphStyle(
                'BrandSubtitle',
                parent=styles['Normal'],
                fontSize=9,
                alignment=0,
                textColor=theme['muted'],
                fontName='Helvetica'
            )

            header_right_style = ParagraphStyle(
                'HeaderRight',
                parent=styles['Normal'],
                fontSize=11,
                alignment=1,
                textColor=theme['primary'],
                fontName='Helvetica-Bold'
            )

            header_small_right = ParagraphStyle(
                'HeaderSmallRight',
                parent=styles['Normal'],
                fontSize=9,
                alignment=1,
                textColor=theme['muted'],
                fontName='Helvetica'
            )

            header_data = [
                [
                    Paragraph("COMERCIALIZADORA TITA", title_style),
                    Paragraph(f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}", header_small_right),
                ],
            ]

            header_table = Table(header_data, colWidths=[4.2*inch, 2.8*inch])
            header_table.setStyle(TableStyle([
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 0),
                ('ALIGN', (0, 0), (0, 0), 'LEFT'),
                ('ALIGN', (1, 0), (1, 0), 'RIGHT')
            ]))

            elements.append(header_table)
            elements.append(Spacer(1, 18))
            
            # 2. INFORMACIÓN EN DOS COLUMNAS
            info_style = ParagraphStyle(
                'InfoStyle',
                parent=styles['Normal'],
                fontSize=10,
                spaceAfter=6,
                fontName='Helvetica'
            )
            
            # Obtener información del vendedor de forma segura
            if not getattr(order, 'seller', None) or getattr(order.seller, 'is_anonymous', False):
                seller_name = 'No asignado'
                seller_email = 'No disponible'
                seller_phone = 'No disponible'
            else:
                seller_name = (
                    order.seller.get_full_name()
                    if hasattr(order.seller, 'get_full_name')
                    else order.seller.username
                )
                seller_email = getattr(order.seller, 'email', 'No disponible')
                seller_phone = getattr(order.seller, 'phone_number', 'No disponible')
            
            # Información en dos columnas - VERSIÓN SIMPLIFICADA
            info_lines = [
                f"<b>Vendedor:</b> {seller_name}",
                f"<b>Email:</b> {seller_email}",
                f"<b>Teléfono:</b> {seller_phone}",
                f"<b>Fecha de orden:</b> {order.order_date.strftime('%d/%m/%Y %H:%M')}",
                f"<b>N° Orden:</b> {order.order_uuid}",
                f"<b>Ubicación:</b> {getattr(order.location, 'name', 'No asignada')}",
            ]
            info_paragraph = Paragraph("<br/>".join(info_lines), info_style)
            info_table = Table([[info_paragraph]], colWidths=[doc.width])
            info_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), theme['light_bg']),
                ('BOX', (0, 0), (-1, -1), 0.8, theme['border']),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('TOPPADDING', (0, 0), (-1, -1), 12),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ]))
            
            elements.append(info_table)
            elements.append(Spacer(1, 25))
            
            # 3. TABLA DE PRODUCTOS (DIRECTAMENTE DESPUÉS DE LA INFORMACIÓN)
            product_header_style = ParagraphStyle(
                'ProductHeader',
                parent=styles['Normal'],
                fontSize=10,
                fontName='Helvetica-Bold',
                textColor=colors.white,
                alignment=1  # Centrado
            )
            
            product_data = [

                [

                    Paragraph('Código', product_header_style),

                    Paragraph('Nombre del Producto', product_header_style),

                    Paragraph('Cant', product_header_style),

                    Paragraph('Valor Unitario', product_header_style),

                    Paragraph('Total', product_header_style)

                ]

            ]



            product_cell_style = ParagraphStyle(

                'ProductCell',

                parent=styles['Normal'],

                fontSize=9,

                fontName='Helvetica'

            )



            order_subtotal = Decimal('0.00')

            order_discount = Decimal('0.00')

            order_total = Decimal('0.00')



            if not hasattr(order, 'items') or not order.items.exists():

                product_data.append(['', 'No hay productos en esta orden', '', '', ''])

            else:

                for item in order.items.all():

                    quantity = item.quantity

                    base_price = item.base_unit_price or item.unit_price

                    line_subtotal = base_price * quantity

                    line_discount = (item.additional_discount_amount or Decimal('0.00')) * quantity

                    item_total = item.unit_price * quantity



                    order_subtotal += line_subtotal

                    order_discount += line_discount

                    order_total += item_total



                    discount_percent = item.additional_discount_percent or Decimal('0.00')

                    discount_label = f"{discount_percent:.0f}% (-{format_currency(line_discount)})"



                    product_data.append([

                        Paragraph(str(item.product_bar_code or 'N/A'), product_cell_style),

                        Paragraph(str(item.product_name), product_cell_style),

                        Paragraph(str(quantity), product_cell_style),

                        Paragraph(format_currency(item.unit_price), product_cell_style),

                        Paragraph(format_currency(item_total), product_cell_style)

                    ])



            table_width = doc.width
            product_table = Table(

                product_data,

                colWidths=[
                    table_width * 0.22,
                    table_width * 0.34,
                    table_width * 0.08,
                    table_width * 0.18,
                    table_width * 0.18
                ],

                repeatRows=1

            )



            product_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), theme['primary']),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, theme['light_bg']]),
                ('ALIGN', (2, 1), (2, -1), 'CENTER'),
                ('ALIGN', (3, 1), (-1, -1), 'RIGHT'),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOX', (0, 0), (-1, -1), 0.6, theme['border']),
                ('INNERGRID', (0, 0), (-1, -1), 0.3, theme['border'])
            ]))

            total_style = ParagraphStyle(
                'TotalStyle',
                parent=styles['Normal'],
                fontSize=10,
                fontName='Helvetica-Bold',
                textColor=theme['primary'],
                alignment=2  # Derecha
            )
            summary_label_style = ParagraphStyle(
                'SummaryLabel',
                parent=styles['Normal'],
                fontSize=10,
                fontName='Helvetica',
                textColor=theme['muted'],
                alignment=0
            )
            summary_bold_label_style = ParagraphStyle(
                'SummaryBoldLabel',
                parent=summary_label_style,
                fontName='Helvetica-Bold',
                textColor=theme['primary']
            )

            elements.append(product_table)
            elements.append(Spacer(1, 14))

            discount_value = getattr(order, 'total_discount', None) or order_discount
            subtotal_value = getattr(order, 'subtotal', None) or order_subtotal
            total_value = getattr(order, 'total_amount', None) or order_total

            summary_data = [
                [Paragraph('Subtotal', summary_label_style), Paragraph(format_currency(subtotal_value), total_style)],
                [Paragraph('Descuento adicional', summary_label_style), Paragraph(f"-{format_currency(discount_value)}", total_style)],
                [Paragraph('Total a pagar', summary_bold_label_style), Paragraph(f"<b>{format_currency(total_value)}</b>", total_style)]
            ]

            summary_table = Table(summary_data, colWidths=[5.21*inch, 1.6*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.white),
                ('BOX', (0, 0), (-1, -1), 0.8, theme['border']),
                ('INNERGRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#dfe4ed')),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ]))

            elements.append(summary_table)
            elements.append(Spacer(1, 14))
            
            # 4. INFORMACIÓN ADICIONAL
            status_display = order.get_status_display() if hasattr(order, 'get_status_display') else 'N/A'
            notes = order.notes if order.notes else "Ninguna"

            details_block = [
                [
                    Paragraph(f"<b>Estado de la orden</b><br/>{status_display}", info_style),
                    Paragraph(f"<b>Observaciones</b><br/>{notes}", info_style)
                ]
            ]
            
            details_table = Table(details_block, colWidths=[3.8*inch, 3.0*inch])
            details_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.white),
                ('BOX', (0, 0), (-1, -1), 0.8, theme['border']),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            elements.append(details_table)
            elements.append(Spacer(1, 16))
            footer_note = ParagraphStyle(
                'FooterNote',
                parent=styles['Normal'],
                fontSize=7,
                alignment=0,
                textColor=colors.HexColor('#5a5f65'),
                fontName='Helvetica'
            )
            elements.append(Paragraph(
                "Los materiales entregados con este documento se reciben por el cliente a entera satisfacción y acorde con el pedido y con el nivel de calidad requerido por el mismo. No se aceptan reclamaciones posteriores a la entrega aceptada.",
                footer_note
            ))
            elements.append(Spacer(1, 10))
            signature_table = Table(
                [[Paragraph("Aceptado, Firma y Sello", footer_note)]],
                colWidths=[doc.width / 2]
            )
            signature_table.setStyle(TableStyle([
                ('LINEABOVE', (0, 0), (-1, -1), 0.5, theme['muted']),
                ('LEFTPADDING', (0, 0), (-1, -1), 0),
                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ]))
            elements.append(signature_table)

            # 5. PIE DE PÁGINA
            elements.append(Spacer(1, 40))
            footer_style = ParagraphStyle(
                'FooterStyle',
                parent=styles['Normal'],
                fontSize=8,
                alignment=1,  # Centrado
                textColor=colors.HexColor('#7f8c8d'),
                fontName='Helvetica'
            )
            elements.append(Paragraph(f"PDF generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}", footer_style))
            
            # Construir PDF
            doc.build(elements)
            
            # Obtener contenido del buffer
            pdf = buffer.getvalue()
            buffer.close()
            
            print(f"✅ PDF generado exitosamente para orden {order.order_uuid}")
            return pdf
            
        except Exception as e:
            print(f"❌ Error generando PDF para orden {order.order_uuid if order else 'N/A'}: {str(e)}")
            # Cerrar buffer en caso de error
            try:
                buffer.close()
            except:
                pass
            raise

    @staticmethod
    def create_pdf_response(order, pdf_content, download=False):
        """Crea una respuesta HTTP con el PDF"""
        try:
            response = HttpResponse(
                pdf_content, 
                content_type='application/pdf'
            )
            
            filename = f"orden_{order.order_uuid}.pdf"
            
            if download:
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
            else:
                response['Content-Disposition'] = f'inline; filename="{filename}"'
                
            return response
            
        except Exception as e:
            print(f"❌ Error creando respuesta PDF: {str(e)}")
            raise
