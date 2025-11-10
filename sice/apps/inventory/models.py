from django.core.exceptions import ValidationError
from django.db import models
from django.db import transaction
from django.db.models import Max
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from apps.base.models import AuditModel
from apps.base.models import BaseModel
from apps.base.models import InventoryItemBase
from apps.product.models import Product
from apps.provider.models import Provider
from apps.warehouse.models import Location
from apps.inventory.types import MovementType
from apps.inventory.types import ReturnReason

class InventoryItem(InventoryItemBase):
    """
    Modelo para representar el stock de un producto en una ubicación específica.
    Hereda de InventoryItemBase que está en la app warehouse.
    """
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='inventory_items',
        verbose_name=_("Producto"),
        help_text=_("Producto en el inventario")
    )
    
    location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name='inventory_items',
        verbose_name=_("Ubicación"),
        help_text=_("Ubicación donde se encuentra el producto")
    )
    
    class Meta:
        verbose_name = _("Item de Inventario")
        verbose_name_plural = _("Items de Inventario")
        unique_together = ['product', 'location']
    
    def __str__(self):
        return f"{self.product.name} - {self.location.name} ({self.quantity})"
    
    def add_quantity(self, quantity, user=None):
        """Añadir cantidad al stock existente"""
        if quantity < 0:
            raise ValidationError(_("No se puede añadir una cantidad negativa."))
        self.update_quantity(self.quantity + quantity, user)
    
    def remove_quantity(self, quantity, user=None):
        """Remover cantidad del stock existente"""
        if quantity < 0:
            raise ValidationError(_("No se puede remover una cantidad negativa."))
        if self.quantity - quantity < 0:
            raise ValidationError(_("No hay suficiente stock para remover esta cantidad."))
        self.update_quantity(self.quantity - quantity, user)
    
    def update_quantity(self, new_quantity, user=None):
        """Actualizar cantidad y registrar cambios"""
        if new_quantity < 0:
            raise ValidationError(_("La cantidad no puede ser negativa."))
        
        old_quantity = self.quantity
        self.quantity = new_quantity
        
        # Registrar cambio en auditoría
        if hasattr(self, 'record_changes'):
            self.record_changes('quantity', old_quantity, new_quantity)
        
        if user and hasattr(self, 'user_modification'):
            self.user_modification = user
        
        self.save()

class InventoryMovement(BaseModel, AuditModel):
    """
    Modelo para registrar movimientos de inventario
    """
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='movements',
        verbose_name=_("Producto"),
        help_text=_("Producto que se mueve")
    )
    
    from_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name='outgoing_movements',
        null=True,
        blank=True,
        verbose_name=_("Ubicación de origen"),
        help_text=_("Ubicación desde donde se mueve el producto")
    )
    
    to_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name='incoming_movements',
        null=True,
        blank=True,
        verbose_name=_("Ubicación de destino"),
        help_text=_("Ubicación hacia donde se mueve el producto")
    )
    
    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
        verbose_name=_("Tipo de movimiento"),
        help_text=_("Tipo de movimiento de inventario")
    )
    
    quantity = models.IntegerField(
        verbose_name=_("Cantidad"),
        help_text=_("Cantidad movida")
    )
    
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Número de referencia"),
        help_text=_("Número de referencia (factura, orden, etc.)")
    )
    
    movement_code = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        verbose_name=_("Código de movimiento"),
        help_text=_("Identificador único del movimiento según su tipo")
    )
    
    notes = models.TextField(
        blank=True,
        verbose_name=_("Notas"),
        help_text=_("Notas adicionales sobre el movimiento")
    )
    
    barcode_scanned = models.BooleanField(
        default=False,
        verbose_name=_("Escaneado con código de barras"),
        help_text=_("Indica si el movimiento fue registrado mediante escaneo de código de barras")
    )
    
    class Meta:
        verbose_name = _("Movimiento de Inventario")
        verbose_name_plural = _("Movimientos de Inventario")
        ordering = ['-creation_date']
    
    def __str__(self):
        return f"{self.movement_code} - {self.get_movement_type_display()} - {self.product.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        """
        CORREGIDO: Save method para generar código y actualizar inventario UNA sola vez
        """
        is_new = self.pk is None
        
        # Generar código único solo para nuevos movimientos
        if is_new and not self.movement_code:
            self.movement_code = self.generate_movement_code()
        
        # ✅ Llamar al save de la clase base PRIMERO
        super().save(*args, **kwargs)
        
        # ✅ Actualizar inventario SOLO para nuevos movimientos
        if is_new:
            #print(f"🆕 Movimiento NUEVO detectado, llamando update_inventory()")
            self.update_inventory()
        #else:
            #print(f"📝 Movimiento EXISTENTE, NO se actualiza inventario")
    
    def generate_movement_code(self):
        """
        Generar un código único basado en el tipo de movimiento
        CORREGIDO: Manejo más simple de números
        """
        from django.db import transaction
        
        # Prefijos según el tipo de movimiento
        prefixes = {
            MovementType.ENTRY: 'EN',
            MovementType.EXIT: 'EX',
            MovementType.ADJUSTMENT: 'AD',
            MovementType.TRANSFER: 'TR',
            MovementType.RETURN: 'RE'
        }
        
        prefix = prefixes.get(self.movement_type, 'MV')
        
        # Obtener el último movimiento del mismo tipo
        last_movement = InventoryMovement.objects.filter(
            movement_type=self.movement_type
        ).order_by('-id').first()
        
        if last_movement and last_movement.movement_code:
            # Extraer el número del último código y incrementarlo
            try:
                last_number = int(last_movement.movement_code.split('-')[1])
                next_number = last_number + 1
            except (IndexError, ValueError):
                next_number = 1
        else:
            next_number = 1
        
        # Formatear el número con ceros a la izquierda
        formatted_number = str(next_number).zfill(6)
        
        return f"{prefix}-{formatted_number}"
    
    def update_inventory(self):
        """
        CORREGIDO: Lógica correcta para cada tipo de movimiento
        SIN duplicaciones y con ubicaciones correctas
        """
        try:
            #print(f"🔄 Actualizando inventario para {self.movement_code} - {self.movement_type} - {self.quantity} unidades")
            
            # MOVIMIENTO DE ENTRADA - SUMAR al stock existente
            if self.movement_type == MovementType.ENTRY and self.to_location:
                #print(f"➕ ENTRADA: Sumando {self.quantity} a ubicación {self.to_location.code}")
                
                # Obtener o crear el item en la ubicación destino
                item, created = InventoryItem.objects.get_or_create(
                    product=self.product,
                    location=self.to_location,
                    defaults={'quantity': 0}  # Si es nuevo, empezar en 0
                )
                
                if created:
                    #print(f"📦 NUEVO item creado en {self.to_location.code} - Stock anterior: 0")
                    item.quantity = self.quantity  # Para nuevos, establecer directamente
                else:
                    #print(f"📦 Item EXISTENTE en {self.to_location.code} - Stock anterior: {item.quantity}")
                    item.quantity += self.quantity  # Para existentes, SUMAR
                
                # Guardar y registrar cambios
                item.save()
                if hasattr(item, 'record_changes'):
                    item.record_changes('quantity', item.quantity - self.quantity, item.quantity)
                if hasattr(item, 'user_modification'):
                    item.user_modification = self.created_by
                    item.save()
                
                #print(f"✅ ENTRADA completada - Stock actual: {item.quantity}")
            
            # MOVIMIENTO DE SALIDA - RESTAR del stock existente  
            elif self.movement_type == MovementType.EXIT and self.from_location:
                #print(f"➖ SALIDA: Restando {self.quantity} de ubicación {self.from_location.code}")
                
                try:
                    item = InventoryItem.objects.get(
                        product=self.product,
                        location=self.from_location
                    )
                    
                    if item.quantity < self.quantity:
                        raise ValidationError(
                            f"Stock insuficiente en {self.from_location.code}. " 
                            f"Disponible: {item.quantity}, Solicitado: {self.quantity}"
                        )
                    
                    #print(f"📦 Stock anterior en {self.from_location.code}: {item.quantity}")
                    old_quantity = item.quantity
                    item.quantity -= self.quantity
                    item.save()
                    
                    # Registrar cambios
                    if hasattr(item, 'record_changes'):
                        item.record_changes('quantity', old_quantity, item.quantity)
                    if hasattr(item, 'user_modification'):
                        item.user_modification = self.created_by
                        item.save()
                    
                    #print(f"✅ SALIDA completada - Stock actual: {item.quantity}")
                    
                except InventoryItem.DoesNotExist:
                    raise ValidationError(
                        f"No existe stock del producto en la ubicación {self.from_location.code}"
                    )
            
            # TRANSFERENCIA - RESTAR de origen y SUMAR a destino
            elif self.movement_type == MovementType.TRANSFER:
                #print(f"🔄 TRANSFERENCIA: {self.quantity} de {self.from_location.code} a {self.to_location.code}")
                
                # Verificar stock en origen
                try:
                    from_item = InventoryItem.objects.get(
                        product=self.product,
                        location=self.from_location
                    )
                    
                    if from_item.quantity < self.quantity:
                        raise ValidationError(
                            f"Stock insuficiente para transferir. "
                            f"Disponible en {self.from_location.code}: {from_item.quantity}"
                        )
                    
                    # RESTAR de origen
                    old_from_quantity = from_item.quantity
                    from_item.quantity -= self.quantity
                    from_item.save()
                    
                    if hasattr(from_item, 'record_changes'):
                        from_item.record_changes('quantity', old_from_quantity, from_item.quantity)
                    if hasattr(from_item, 'user_modification'):
                        from_item.user_modification = self.created_by
                        from_item.save()
                    
                    #print(f"✅ Restadas {self.quantity} unidades de {self.from_location.code}")
                    
                except InventoryItem.DoesNotExist:
                    raise ValidationError(
                        f"No existe stock en la ubicación de origen {self.from_location.code}"
                    )
                
                # SUMAR a destino
                to_item, created = InventoryItem.objects.get_or_create(
                    product=self.product,
                    location=self.to_location,
                    defaults={'quantity': 0}
                )
                
                old_to_quantity = to_item.quantity
                to_item.quantity += self.quantity
                to_item.save()
                
                if hasattr(to_item, 'record_changes'):
                    to_item.record_changes('quantity', old_to_quantity, to_item.quantity)
                if hasattr(to_item, 'user_modification'):
                    to_item.user_modification = self.created_by
                    to_item.save()
                
                #print(f"✅ Sumadas {self.quantity} unidades a {self.to_location.code}")
            
            # AJUSTE - ESTABLECER cantidad específica
            elif self.movement_type == MovementType.ADJUSTMENT and self.to_location:
                #print(f"⚙️ AJUSTE: Estableciendo {self.quantity} en {self.to_location.code}")
                
                item, created = InventoryItem.objects.get_or_create(
                    product=self.product,
                    location=self.to_location,
                    defaults={'quantity': self.quantity}
                )
                
                if not created:
                    old_quantity = item.quantity
                    item.quantity = self.quantity
                    item.save()
                    
                    if hasattr(item, 'record_changes'):
                        item.record_changes('quantity', old_quantity, item.quantity)
                    if hasattr(item, 'user_modification'):
                        item.user_modification = self.created_by
                        item.save()
                
                #print(f"✅ AJUSTE completado - Stock actual: {item.quantity}")
            
            # DEVOLUCIÓN - SUMAR al stock existente
            elif self.movement_type == MovementType.RETURN and self.to_location:
                #print(f"🔄 DEVOLUCIÓN: Sumando {self.quantity} a {self.to_location.code}")
                
                item, created = InventoryItem.objects.get_or_create(
                    product=self.product,
                    location=self.to_location,
                    defaults={'quantity': 0}
                )
                
                old_quantity = item.quantity
                item.quantity += self.quantity
                item.save()
                
                if hasattr(item, 'record_changes'):
                    item.record_changes('quantity', old_quantity, item.quantity)
                if hasattr(item, 'user_modification'):
                    item.user_modification = self.created_by
                    item.save()
                
                #print(f"✅ DEVOLUCIÓN completada - Stock actual: {item.quantity}")
            
            #print("🎯 update_inventory completado exitosamente")
            
        except ValidationError as e:
            #print(f"❌ Error de validación en update_inventory: {str(e)}")
            # Revertir el movimiento si falla
            if self.pk:
                self.delete()
            raise e
        except Exception as e:
            print(f"❌ Error inesperado en update_inventory: {str(e)}")
            if self.pk:
                self.delete()
            raise ValidationError(_(f"Error actualizando inventario: {str(e)}"))

class InventoryReturn(BaseModel, AuditModel):
    """
    Modelo para gestionar devoluciones de inventario
    """
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='returns',
        verbose_name=_("Producto"),
        help_text=_("Producto devuelto")
    )
    
    from_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name='returns_from',
        verbose_name=_("Ubicación de origen"),
        help_text=_("Ubicación desde donde se devuelve el producto")
    )
    
    to_location = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        related_name='returns_to',
        verbose_name=_("Ubicación de destino"),
        help_text=_("Ubicación hacia donde se devuelve el producto")
    )
    
    quantity = models.IntegerField(
        verbose_name=_("Cantidad"),
        help_text=_("Cantidad devuelta")
    )
    
    reason = models.CharField(
        max_length=20,
        choices=ReturnReason.choices,
        verbose_name=_("Razón de la devolución"),
        help_text=_("Razón por la cual se devuelve el producto")
    )
    
    reason_details = models.TextField(
        blank=True,
        verbose_name=_("Detalles de la razón"),
        help_text=_("Detalles adicionales sobre la razón de la devolución")
    )
    
    provider = models.ForeignKey(
        Provider,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='returns',
        verbose_name=_("Proveedor"),
        help_text=_("Proveedor al que se devuelve el producto")
    )
    
    movement = models.OneToOneField(
        InventoryMovement,
        on_delete=models.CASCADE,
        related_name='return_movement',
        verbose_name=_("Movimiento asociado"),
        help_text=_("Movimiento de inventario asociado a esta devolución")
    )
    
    class Meta:
        verbose_name = _("Devolución de Inventario")
        verbose_name_plural = _("Devoluciones de Inventario")
    
    def __str__(self):
        return f"Devolución - {self.product.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        """
        Sobrescribir save para crear automáticamente el movimiento de devolución
        """
        if not self.movement_id:
            # Crear movimiento de devolución
            movement = InventoryMovement.objects.create(
                product=self.product,
                from_location=self.from_location,
                to_location=self.to_location,
                movement_type=MovementType.RETURN,
                quantity=self.quantity,
                reference_number=f"RET-{self.id}" if self.id else "RET-TEMP",
                notes=f"Devolución: {self.get_reason_display()} - {self.reason_details}",
                barcode_scanned=False,
                created_by=self.created_by
            )
            self.movement = movement
        
        super().save(*args, **kwargs)

class StockAlert(BaseModel, AuditModel):
    """
    Modelo para alertas de stock
    """
    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name=_("Item de inventario"),
        help_text=_("Item de inventario con alerta")
    )
    
    alert_type = models.CharField(
        max_length=20,
        choices=[('low', _('Stock bajo')), ('high', _('Stock alto'))],
        verbose_name=_("Tipo de alerta"),
        help_text=_("Tipo de alerta de stock")
    )
    
    message = models.TextField(
        verbose_name=_("Mensaje"),
        help_text=_("Mensaje descriptivo de la alerta")
    )
    
    is_resolved = models.BooleanField(
        default=False,
        verbose_name=_("Resuelta"),
        help_text=_("Indica si la alerta ha sido resuelta")
    )
    
    resolved_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Fecha de resolución"),
        help_text=_("Fecha y hora cuando se resolvió la alerta")
    )
    
    class Meta:
        verbose_name = _("Alerta de Stock")
        verbose_name_plural = _("Alertas de Stock")
    
    def __str__(self):
        return f"Alerta: {self.inventory_item.product.name} - {self.get_alert_type_display()}"
    
    def resolve(self, user=None):
        """Marcar la alerta como resuelta"""
        self.is_resolved = True
        self.resolved_date = timezone.now()
        # user_modification está en AuditModel, así que se actualiza automáticamente
        self.save()
        
