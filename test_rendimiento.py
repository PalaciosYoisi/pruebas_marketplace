import random
import re
from locust import HttpUser, task, between

class MarketplaceStressTest(HttpUser):
    wait_time = between(4, 8)
    
    # AJUSTA ESTE NÚMERO al total que te dio el Seeder
    TOTAL_PRODUCTOS_EN_BD = 659

    def on_start(self):
        self.csrf_token = None
        self.email_usuario = None
        self.password_fija = "password123"
        self.autenticado = False
        
        self.preparar_sesion()
        if self.csrf_token:
            self.registrar_y_loguear()

    def preparar_sesion(self):
        # CORREGIDO: Se agregó catch_response=True
        with self.client.get("/login", catch_response=True) as response:
            match = re.search(r'name="csrf-token" content="([^"]+)"', response.text)
            self.csrf_token = match.group(1) if match else None

    def registrar_y_loguear(self):
        id_r = random.randint(100000, 999999)
        self.email_usuario = f"locust_{id_r}@test.com"
        
        reg_data = {
            "_token": self.csrf_token,
            "nombre": "User", "apellido": "Locust",
            "correo": self.email_usuario,
            "cedula": str(id_r),
            "contrasena": self.password_fija,
            "rol": "comprador", "terminos": "on"
        }
        self.client.post("/auth/register", data=reg_data, headers={"X-Requested-With": "XMLHttpRequest"})
        
        # CORREGIDO: Se agregó catch_response=True
        with self.client.post("/auth/login", data={"_token": self.csrf_token, "correo": self.email_usuario, "contrasena": self.password_fija}, catch_response=True) as resp:
            if resp.status_code in [200, 302]:
                self.autenticado = True
                print(f"✅ Usuario {self.email_usuario} autenticado.")

    @task
    def flujo_compra_doble(self):
        if not self.autenticado:
            return

        self.client.get("/marketplace", name="01_Marketplace")

        # Seleccionamos 2 productos distintos
        productos_a_comprar = random.sample(range(1, self.TOTAL_PRODUCTOS_EN_BD + 1), 2)
        
        headers = {
            "X-CSRF-TOKEN": self.csrf_token, 
            "X-Requested-With": "XMLHttpRequest"
        }

        # AGREGAR 2 PRODUCTOS
        for id_p in productos_a_comprar:
            id_str = str(id_p)
            # CORREGIDO: Se agregó catch_response=True
            with self.client.post("/carrito/agregar", 
                                 data={"_token": self.csrf_token, "id_producto": id_str, "cantidad": 1}, 
                                 headers=headers, 
                                 name="/carrito/agregar (x2)",
                                 catch_response=True) as r:
                if r.status_code == 200:
                    r.success()
                else:
                    r.failure(f"Error al añadir producto {id_str}")
                    return 

        # PROCEDER AL PAGO
        checkout_data = {
            "_token": self.csrf_token,
            "metodo_pago": "efectivo",
            "direccion_envio": "Barrio Centro, Quibdó",
            "telefono": "3100000000"
        }

        # OPCIONAL: cargar la página de checkout antes del POST para asegurar la sesión y el CSRF
        self.client.get("/checkout", name="02_Checkout")

        with self.client.post("/checkout/procesar-pago", data=checkout_data, headers=headers, catch_response=True, name="03_Checkout/ProcesarPago") as resp:
            if resp.status_code in [200, 302]:
                print(f"💰 COMPRA EXITOSA (2 items) - {self.email_usuario}")
                resp.success()
            else:
                resp.failure(f"Fallo en el checkout: {resp.status_code} - {resp.text}")