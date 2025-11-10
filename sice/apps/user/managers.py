from django.contrib.auth.base_user import BaseUserManager

class CustomUserManager(BaseUserManager):

    def _create_user(self,  email, username, phone_number, password, is_staff, is_superuser, **extra_fields):
        
        if not username:
            raise ValueError('Debe tener el alias')
        if not email:
            raise ValueError('El usuario debe tener correo')
        email = self.normalize_email(email)
        
        user = self.model(
            username=username,
            email=email,
            phone_number=phone_number,
            is_staff=is_staff,
            is_superuser=is_superuser,
            **extra_fields
            )
        if password:
            user.set_password(password)
        
        user.save(using=self._db)
        return user

    def create_user(self, email,  username, phone_number, password=None, **extra_fields):
        return self._create_user(email, username, phone_number, password, False, False, **extra_fields)

    def create_superuser(self,  email, username, phone_number, password=None, **extra_fields):
        user=self._create_user(email, username, phone_number, password, True, True, **extra_fields)
        user.save(using=self._db)
        return user
