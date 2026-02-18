# apps/order/views_excel.py
from openpyxl import Workbook
from openpyxl.styles import Font
from django.http import HttpResponse
from rest_framework.views import APIView

from apps.user.permissions import IsSupervisorOrAdmin

class AccountsReceivableExportView(APIView):
    permission_classes = [IsSupervisorOrAdmin]

    def get(self, request):
        qs = self.get_queryset()  # mismo filtro que la vista anterior
        wb = Workbook()
        ws = wb.active
        ws.title = "Cuentas por Cobrar"
        headers = ['UUID', 'Cliente', 'NIT/Cédula', 'Monto', 'Fecha Orden', 'Fecha Vencimiento', 'Días de atraso']
        ws.append(headers)
        for col in range(1, len(headers)+1):
            ws.cell(row=1, column=col).font = Font(bold=True)

        today = timezone.now().date()
        for order in qs:
            days = (today - order.due_date).days if order.due_date else 0
            ws.append([
                str(order.order_uuid),
                order.client.get_full_name,
                order.client.tax_id,
                float(order.total_amount),
                order.order_date.date(),
                order.due_date,
                days
            ])

        # Ajustar ancho de columnas
        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            ws.column_dimensions[col_letter].width = max_length + 2

        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="cuentas_por_cobrar.xlsx"'
        wb.save(response)
        return response