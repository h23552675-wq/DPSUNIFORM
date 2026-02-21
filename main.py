# dps_uniforms_app.py - Полная версия с TXT отчетами и исправлениями
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
import hashlib
import random
import string
import pyodbc
from tkcalendar import DateEntry
import sys
import os

# ==================== КОНФИГУРАЦИЯ ПОДКЛЮЧЕНИЯ ====================
DB_CONFIG = {
    'server': 'localhost',
    'driver': '{ODBC Driver 17 for SQL Server}',
    'database': 'DPSUniformsDB',
    'trusted_connection': 'yes'
}

# ==================== ЦВЕТОВАЯ СХЕМА ====================
COLORS = {
    'primary': '#2563eb',
    'primary_dark': '#1e40af',
    'secondary': '#1e293b',
    'success': '#10b981',
    'danger': '#ef4444',
    'warning': '#f59e0b',
    'light': '#f8fafc',
    'dark': '#0f172a',
    'gray': '#64748b',
    'white': '#ffffff',
    'border': '#e2e8f0'
}

# ==================== КЛАСС ДЛЯ РАБОТЫ С БД ====================
class Database:
    def __init__(self):
        self.connection = None
        self.cursor = None
        self.current_user = None
        
    def connect(self):
        try:
            conn_str = (
                f"DRIVER={DB_CONFIG['driver']};"
                f"SERVER={DB_CONFIG['server']};"
                f"DATABASE={DB_CONFIG['database']};"
                f"Trusted_Connection={DB_CONFIG['trusted_connection']};"
            )
            self.connection = pyodbc.connect(conn_str, timeout=10, autocommit=False)
            self.cursor = self.connection.cursor()
            return True, "Подключение успешно"
        except Exception as e:
            self.connection = None
            self.cursor = None
            return False, str(e)
    
    # ========== АВТОРИЗАЦИЯ И РЕГИСТРАЦИЯ ==========
    def login(self, login, password, captcha, ip='127.0.0.1'):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                SELECT CaptchaID FROM CaptchaLog 
                WHERE CaptchaCode = ? AND IsUsed = 0 
                AND ExpiresAt > GETDATE()
            """, (captcha,))
            
            captcha_result = self.cursor.fetchone()
            if not captcha_result:
                return False, "Неверная капча"
            
            self.cursor.execute("UPDATE CaptchaLog SET IsUsed = 1 WHERE CaptchaID = ?", 
                              (captcha_result[0],))
            
            password_hash = hashlib.md5(password.encode()).hexdigest()
            
            self.cursor.execute("""
                SELECT u.UserID, u.FullName, r.RoleName, u.RoleID
                FROM Users u
                JOIN Roles r ON u.RoleID = r.RoleID
                WHERE u.Login = ? AND u.PasswordHash = ? AND u.IsActive = 1
            """, (login, password_hash))
            
            user = self.cursor.fetchone()
            if user:
                self.current_user = {
                    'id': user[0],
                    'name': user[1],
                    'role': user[2],
                    'role_id': user[3]
                }
                self.connection.commit()
                return True, "Успешная авторизация"
            else:
                return False, "Неверный логин или пароль"
        except Exception as e:
            return False, f"Ошибка авторизации: {str(e)}"
    
    def register(self, login, password, fullname, phone, email, captcha):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                SELECT CaptchaID FROM CaptchaLog 
                WHERE CaptchaCode = ? AND IsUsed = 0 
                AND ExpiresAt > GETDATE()
            """, (captcha,))
            
            captcha_result = self.cursor.fetchone()
            if not captcha_result:
                return False, "Неверная капча"
            
            self.cursor.execute("UPDATE CaptchaLog SET IsUsed = 1 WHERE CaptchaID = ?", 
                              (captcha_result[0],))
            
            self.cursor.execute("SELECT UserID FROM Users WHERE Login = ?", (login,))
            if self.cursor.fetchone():
                return False, "Логин уже существует"
            
            password_hash = hashlib.md5(password.encode()).hexdigest()
            
            self.cursor.execute("""
                INSERT INTO Users (Login, PasswordHash, RoleID, FullName, Phone, Email)
                VALUES (?, ?, 3, ?, ?, ?)
            """, (login, password_hash, fullname, phone, email))
            
            self.connection.commit()
            return True, "Регистрация успешна"
        except Exception as e:
            return False, f"Ошибка регистрации: {str(e)}"
    
    def create_captcha(self, ip='127.0.0.1'):
        try:
            if not self.cursor:
                return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            
            code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            expires_at = datetime.now() + timedelta(minutes=10)
            
            self.cursor.execute("""
                INSERT INTO CaptchaLog (CaptchaCode, IPAddress, ExpiresAt)
                VALUES (?, ?, ?)
            """, (code, ip, expires_at))
            
            self.connection.commit()
            return code
        except:
            return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    
    # ========== УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ ==========
    def get_users(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    u.UserID,
                    u.Login,
                    u.FullName,
                    r.RoleName,
                    CASE WHEN u.IsActive = 1 THEN 'Активен' ELSE 'Заблокирован' END as Status,
                    ISNULL(u.Email, '-') as Email,
                    ISNULL(u.Phone, '-') as Phone,
                    FORMAT(u.CreatedAt, 'dd.MM.yyyy HH:mm') as CreatedDate
                FROM Users u
                JOIN Roles r ON u.RoleID = r.RoleID
                ORDER BY u.UserID
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def get_roles(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("SELECT RoleID, RoleName FROM Roles ORDER BY RoleName")
            return self.cursor.fetchall()
        except:
            return []
    
    def add_user(self, login, password, fullname, role_id, phone, email):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("SELECT UserID FROM Users WHERE Login = ?", (login,))
            if self.cursor.fetchone():
                return False, "Логин уже существует"
            
            password_hash = hashlib.md5(password.encode()).hexdigest()
            
            self.cursor.execute("""
                INSERT INTO Users (Login, PasswordHash, RoleID, FullName, Phone, Email, IsActive)
                VALUES (?, ?, ?, ?, ?, ?, 1)
            """, (login, password_hash, role_id, fullname, phone, email))
            
            self.connection.commit()
            return True, "Пользователь успешно добавлен"
        except Exception as e:
            return False, f"Ошибка добавления: {str(e)}"
    
    def update_user_status(self, user_id, is_active):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                UPDATE Users SET IsActive = ? WHERE UserID = ?
            """, (1 if is_active else 0, user_id))
            
            self.connection.commit()
            return True, "Статус пользователя обновлен"
        except Exception as e:
            return False, f"Ошибка обновления: {str(e)}"
    
    def update_user_role(self, user_id, role_id):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                UPDATE Users SET RoleID = ? WHERE UserID = ?
            """, (role_id, user_id))
            
            self.connection.commit()
            return True, "Роль пользователя обновлена"
        except Exception as e:
            return False, f"Ошибка обновления: {str(e)}"
    
    def delete_user(self, user_id):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            if user_id == self.current_user['id']:
                return False, "Нельзя удалить самого себя"
            
            self.cursor.execute("DELETE FROM Users WHERE UserID = ?", (user_id,))
            self.connection.commit()
            return True, "Пользователь удален"
        except Exception as e:
            return False, f"Ошибка удаления: {str(e)}"
    
    # ========== ПРОИЗВОДСТВЕННЫЕ ЗАКАЗЫ ==========
    def get_all_orders(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    po.OrderID,
                    p.ProductName,
                    po.QuantityOrdered,
                    CASE 
                        WHEN po.Status = 'запланирован' THEN 'Запланирован'
                        WHEN po.Status = 'в_производстве' THEN 'В производстве'
                        WHEN po.Status = 'готово' THEN 'Готово'
                        WHEN po.Status = 'отменен' THEN 'Отменен'
                        ELSE po.Status
                    END as Status,
                    po.Status as StatusCode,
                    FORMAT(po.CreatedAt, 'dd.MM.yyyy HH:mm') as CreatedDate,
                    u.FullName as CreatedBy,
                    FORMAT(po.PlannedEndDate, 'dd.MM.yyyy') as Deadline,
                    FORMAT(po.ActualEndDate, 'dd.MM.yyyy HH:mm') as CompletedDate,
                    po.ProductID,
                    p.Color,
                    p.BasePrice
                FROM ProductionOrders po
                JOIN Products p ON po.ProductID = p.ProductID
                JOIN Users u ON po.CreatedBy = u.UserID
                ORDER BY po.OrderID DESC
            """)
            return self.cursor.fetchall()
        except Exception as e:
            print(f"Error in get_all_orders: {e}")
            return []
    
    def get_order_details(self, order_id):
        try:
            if not self.cursor:
                return None
            self.cursor.execute("""
                SELECT 
                    po.OrderID,
                    p.ProductName,
                    p.Description,
                    p.Color,
                    p.SizeRange,
                    po.QuantityOrdered,
                    CASE 
                        WHEN po.Status = 'запланирован' THEN 'Запланирован'
                        WHEN po.Status = 'в_производстве' THEN 'В производстве'
                        WHEN po.Status = 'готово' THEN 'Готово'
                        WHEN po.Status = 'отменен' THEN 'Отменен'
                        ELSE po.Status
                    END as Status,
                    FORMAT(po.CreatedAt, 'dd.MM.yyyy HH:mm') as CreatedDate,
                    u.FullName as CreatedBy,
                    FORMAT(po.PlannedEndDate, 'dd.MM.yyyy') as PlannedEndDate,
                    FORMAT(po.ActualEndDate, 'dd.MM.yyyy HH:mm') as ActualEndDate,
                    po.PlannedStartDate,
                    po.ActualStartDate,
                    p.BasePrice,
                    (p.BasePrice * po.QuantityOrdered) as TotalPrice
                FROM ProductionOrders po
                JOIN Products p ON po.ProductID = p.ProductID
                JOIN Users u ON po.CreatedBy = u.UserID
                WHERE po.OrderID = ?
            """, (order_id,))
            return self.cursor.fetchone()
        except Exception as e:
            print(f"Error in get_order_details: {e}")
            return None
    
    def create_order(self, product_id, quantity, plan_date):
        try:
            if not self.cursor or not self.current_user:
                return False, "Нет подключения к базе данных или пользователь не авторизован"
            
            # Проверяем наличие материалов
            self.cursor.execute("""
                SELECT 
                    CASE 
                        WHEN EXISTS (
                            SELECT 1 FROM ProductMaterials pm
                            JOIN MaterialStock ms ON pm.MaterialID = ms.MaterialID
                            WHERE pm.ProductID = ? AND ms.QuantityInStock < pm.QuantityRequired * ?
                        ) THEN 0 ELSE 1 
                    END as IsAvailable
            """, (product_id, quantity))
            
            is_available = self.cursor.fetchone()[0]
            status = 'в_производстве' if is_available else 'запланирован'
            
            self.cursor.execute("""
                INSERT INTO ProductionOrders 
                (ProductID, QuantityOrdered, PlannedEndDate, CreatedBy, Status, CreatedAt, PlannedStartDate)
                VALUES (?, ?, ?, ?, ?, GETDATE(), GETDATE())
            """, (product_id, quantity, plan_date, self.current_user['id'], status))
            
            self.connection.commit()
            return True, f"Заказ создан успешно. Статус: {'В производстве' if is_available else 'Запланирован'}"
        except Exception as e:
            return False, str(e)
    
    def update_order_status(self, order_id, new_status):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            if new_status == 'готово':
                # Получаем информацию о заказе
                self.cursor.execute("""
                    SELECT ProductID, QuantityOrdered FROM ProductionOrders WHERE OrderID = ?
                """, (order_id,))
                order = self.cursor.fetchone()
                
                if order:
                    # Проверяем наличие материалов
                    self.cursor.execute("""
                        SELECT 
                            CASE 
                                WHEN EXISTS (
                                    SELECT 1 FROM ProductMaterials pm
                                    JOIN MaterialStock ms ON pm.MaterialID = ms.MaterialID
                                    WHERE pm.ProductID = ? AND ms.QuantityInStock < pm.QuantityRequired * ?
                                ) THEN 0 ELSE 1 
                            END as IsAvailable
                    """, (order[0], order[1]))
                    
                    is_available = self.cursor.fetchone()[0]
                    
                    if not is_available:
                        return False, "Невозможно завершить заказ: недостаточно материалов на складе"
                    
                    # Обновляем статус заказа
                    self.cursor.execute("""
                        UPDATE ProductionOrders 
                        SET Status = ?, ActualEndDate = GETDATE()
                        WHERE OrderID = ?
                    """, (new_status, order_id))
                    
                    # Обновляем склад готовой продукции
                    self.cursor.execute("""
                        MERGE ReadyProducts AS target
                        USING (SELECT ? as ProductID, ? as Quantity) AS source
                        ON (target.ProductID = source.ProductID)
                        WHEN MATCHED THEN
                            UPDATE SET QuantityInStock = target.QuantityInStock + source.Quantity,
                                     LastUpdated = GETDATE()
                        WHEN NOT MATCHED THEN
                            INSERT (ProductID, QuantityInStock, LastUpdated)
                            VALUES (source.ProductID, source.Quantity, GETDATE());
                    """, (order[0], order[1]))
                    
                    # Списание материалов
                    self.cursor.execute("""
                        UPDATE ms
                        SET ms.QuantityInStock = ms.QuantityInStock - (pm.QuantityRequired * ?)
                        FROM MaterialStock ms
                        JOIN ProductMaterials pm ON ms.MaterialID = pm.MaterialID
                        WHERE pm.ProductID = ?
                    """, (order[1], order[0]))
                    
            elif new_status == 'в_производстве':
                self.cursor.execute("""
                    UPDATE ProductionOrders 
                    SET Status = ?, ActualStartDate = GETDATE()
                    WHERE OrderID = ?
                """, (new_status, order_id))
            else:
                self.cursor.execute("""
                    UPDATE ProductionOrders SET Status = ? WHERE OrderID = ?
                """, (new_status, order_id))
            
            self.connection.commit()
            return True, "Статус заказа обновлен"
        except Exception as e:
            return False, f"Ошибка обновления статуса: {str(e)}"
    
    def cancel_order(self, order_id):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                UPDATE ProductionOrders 
                SET Status = 'отменен'
                WHERE OrderID = ? AND Status NOT IN ('готово', 'отменен')
            """, (order_id,))
            
            if self.cursor.rowcount == 0:
                return False, "Невозможно отменить заказ (заказ уже выполнен или отменен)"
            
            self.connection.commit()
            return True, "Заказ отменен"
        except Exception as e:
            return False, f"Ошибка отмены заказа: {str(e)}"
    
    # ========== МАТЕРИАЛЫ И СКЛАД ==========
    def get_materials_stock(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    m.MaterialID,
                    m.MaterialName,
                    FORMAT(ms.QuantityInStock, 'N2') as QuantityInStock,
                    m.Unit,
                    FORMAT(m.PricePerUnit, 'N2') as PricePerUnit,
                    FORMAT(m.MinStock, 'N2') as MinStock,
                    CASE 
                        WHEN ms.QuantityInStock < m.MinStock THEN 'Недостаток'
                        ELSE 'Норма'
                    END as Status,
                    FORMAT(ms.QuantityInStock * m.PricePerUnit, 'N2') as TotalValue
                FROM MaterialStock ms
                JOIN Materials m ON ms.MaterialID = m.MaterialID
                ORDER BY 
                    CASE WHEN ms.QuantityInStock < m.MinStock THEN 0 ELSE 1 END,
                    m.MaterialName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def get_all_materials(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT MaterialID, MaterialName, Unit, PricePerUnit, MinStock
                FROM Materials
                ORDER BY MaterialName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def get_suppliers(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT SupplierID, SupplierName, ContactPerson, Phone, Email
                FROM Suppliers
                ORDER BY SupplierName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def receive_materials(self, supplier_id, material_id, quantity, price_per_unit):
        try:
            if not self.cursor or not self.current_user:
                return False, "Нет подключения к базе данных или пользователь не авторизован"
            
            total_cost = quantity * price_per_unit
            
            # Добавляем запись о поступлении
            self.cursor.execute("""
                INSERT INTO MaterialSupplies 
                (SupplierID, MaterialID, Quantity, TotalCost, ReceivedBy, SupplyDate)
                VALUES (?, ?, ?, ?, ?, GETDATE())
            """, (supplier_id, material_id, quantity, total_cost, self.current_user['id']))
            
            # Триггер автоматически обновит MaterialStock
            
            self.connection.commit()
            return True, f"Материалы успешно приняты на склад. Сумма: {total_cost:,.2f} руб."
        except Exception as e:
            return False, f"Ошибка приемки: {str(e)}"
    
    def update_min_stock(self, material_id, min_stock):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            self.cursor.execute("""
                UPDATE Materials SET MinStock = ? WHERE MaterialID = ?
            """, (min_stock, material_id))
            
            self.connection.commit()
            return True, "Минимальный запас обновлен"
        except Exception as e:
            return False, f"Ошибка обновления: {str(e)}"
    
    # ========== ПРОДУКТЫ ==========
    def get_products(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT ProductID, ProductName, Color, BasePrice, Description, SizeRange
                FROM Products
                ORDER BY ProductName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def get_product_materials(self, product_id):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    m.MaterialName,
                    pm.QuantityRequired,
                    m.Unit,
                    FORMAT(pm.QuantityRequired * m.PricePerUnit, 'N2') as CostPerUnit
                FROM ProductMaterials pm
                JOIN Materials m ON pm.MaterialID = m.MaterialID
                WHERE pm.ProductID = ?
                ORDER BY m.MaterialName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def calculate_material_requirements(self, product_id, quantity):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    m.MaterialName,
                    FORMAT(pm.QuantityRequired * ?, 'N2') as Required,
                    FORMAT(ms.QuantityInStock, 'N2') as Available,
                    m.Unit,
                    CASE 
                        WHEN ms.QuantityInStock >= pm.QuantityRequired * ? THEN 'Достаточно'
                        ELSE 'Не хватает'
                    END as Status,
                    FORMAT(pm.QuantityRequired * ? * m.PricePerUnit, 'N2') as Cost,
                    FORMAT(CASE 
                        WHEN ms.QuantityInStock >= pm.QuantityRequired * ? THEN 0
                        ELSE (pm.QuantityRequired * ? - ms.QuantityInStock) * m.PricePerUnit
                    END, 'N2') as RequiredCost
                FROM ProductMaterials pm
                JOIN Materials m ON pm.MaterialID = m.MaterialID
                JOIN MaterialStock ms ON m.MaterialID = ms.MaterialID
                WHERE pm.ProductID = ?
            """, (quantity, quantity, quantity, quantity, quantity, product_id))
            return self.cursor.fetchall()
        except:
            return []
    
    # ========== ГОТОВАЯ ПРОДУКЦИЯ ==========
    def get_ready_products(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    p.ProductID,
                    p.ProductName,
                    p.Color,
                    rp.QuantityInStock,
                    FORMAT(p.BasePrice, 'N2') as BasePrice,
                    FORMAT(rp.QuantityInStock * p.BasePrice, 'N2') as TotalValue,
                    FORMAT(rp.LastUpdated, 'dd.MM.yyyy HH:mm') as LastUpdated
                FROM ReadyProducts rp
                JOIN Products p ON rp.ProductID = p.ProductID
                ORDER BY p.ProductName
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def ship_products(self, product_id, quantity):
        try:
            if not self.cursor:
                return False, "Нет подключения к базе данных"
            
            # Проверяем наличие
            self.cursor.execute("""
                SELECT QuantityInStock FROM ReadyProducts WHERE ProductID = ?
            """, (product_id,))
            
            result = self.cursor.fetchone()
            if not result or result[0] < quantity:
                return False, f"Недостаточно продукции на складе. Доступно: {result[0] if result else 0} шт."
            
            # Списание со склада
            self.cursor.execute("""
                UPDATE ReadyProducts 
                SET QuantityInStock = QuantityInStock - ?,
                    LastUpdated = GETDATE()
                WHERE ProductID = ?
            """, (quantity, product_id))
            
            self.connection.commit()
            return True, f"Продукция отгружена: {quantity} шт."
        except Exception as e:
            return False, f"Ошибка отгрузки: {str(e)}"
    
    # ========== ОТЧЕТЫ В TXT ==========
    def get_production_report(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    po.OrderID,
                    p.ProductName,
                    po.QuantityOrdered,
                    CASE 
                        WHEN po.Status = 'запланирован' THEN 'Запланирован'
                        WHEN po.Status = 'в_производстве' THEN 'В производстве'
                        WHEN po.Status = 'готово' THEN 'Готов'
                        ELSE po.Status
                    END as Status,
                    FORMAT(po.CreatedAt, 'dd.MM.yyyy HH:mm') as CreatedDate,
                    u.FullName as Manager,
                    FORMAT(po.PlannedEndDate, 'dd.MM.yyyy') as PlanDate,
                    FORMAT(po.ActualEndDate, 'dd.MM.yyyy HH:mm') as FactDate,
                    DATEDIFF(day, po.CreatedAt, ISNULL(po.ActualEndDate, GETDATE())) as Duration,
                    p.Color,
                    FORMAT(p.BasePrice * po.QuantityOrdered, 'N2') as TotalPrice
                FROM ProductionOrders po
                JOIN Products p ON po.ProductID = p.ProductID
                JOIN Users u ON po.CreatedBy = u.UserID
                ORDER BY po.OrderID DESC
            """)
            return self.cursor.fetchall()
        except:
            return []
    
    def get_materials_consumption_report(self):
        try:
            if not self.cursor:
                return []
            self.cursor.execute("""
                SELECT 
                    m.MaterialName,
                    SUM(pm.QuantityRequired * po.QuantityOrdered) as TotalConsumed,
                    m.Unit,
                    FORMAT(SUM(pm.QuantityRequired * po.QuantityOrdered * m.PricePerUnit), 'N2') as TotalCost,
                    COUNT(DISTINCT po.OrderID) as OrdersCount,
                    FORMAT(AVG(pm.QuantityRequired * po.QuantityOrdered), 'N2') as AvgPerOrder
                FROM ProductionOrders po
                JOIN ProductMaterials pm ON po.ProductID = pm.ProductID
                JOIN Materials m ON pm.MaterialID = m.MaterialID
                WHERE po.Status = 'готово'
                GROUP BY m.MaterialName, m.Unit, m.MaterialID 
                ORDER BY TotalConsumed DESC
            """)
            return self.cursor.fetchall()
        except:
            return []

# ==================== КЛАСС КАПЧИ ====================
class CaptchaWidget(tk.Frame):
    def __init__(self, master, db, **kwargs):
        super().__init__(master, **kwargs)
        self.db = db
        self.captcha_code = None
        self.configure(bg=COLORS['white'])
        self.setup_ui()
        self.refresh_captcha()
    
    def setup_ui(self):
        self.canvas = tk.Canvas(self, width=200, height=50, bg=COLORS['white'], 
                               highlightthickness=1, highlightbackground=COLORS['border'])
        self.canvas.pack(side='left', padx=(0, 10))
        
        refresh_btn = tk.Button(self, text="🔄", command=self.refresh_captcha,
                               bg=COLORS['light'], fg=COLORS['dark'],
                               font=('Arial', 14), width=3, bd=1,
                               relief=tk.RAISED, cursor='hand2')
        refresh_btn.pack(side='left')
    
    def refresh_captcha(self):
        self.captcha_code = self.db.create_captcha()
        self.draw_captcha()
    
    def draw_captcha(self):
        self.canvas.delete("all")
        self.canvas.create_rectangle(0, 0, 200, 50, fill=COLORS['white'], outline=COLORS['border'])
        
        for _ in range(150):
            x = random.randint(0, 200)
            y = random.randint(0, 50)
            self.canvas.create_line(x, y, x+1, y+1, fill='#cbd5e1')
        
        x = 20
        colors_list = ['#2563eb', '#dc2626', '#16a34a', '#9333ea', '#ea580c']
        
        for i, char in enumerate(self.captcha_code):
            font_size = random.randint(20, 26)
            angle = random.randint(-15, 15)
            color = colors_list[i % len(colors_list)]
            
            self.canvas.create_text(x, 25, text=char, 
                                  font=('Arial', font_size, 'bold'),
                                  fill=color, angle=angle)
            x += random.randint(25, 30)

# ==================== ОКНО АВТОРИЗАЦИИ ====================
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.title("DPS Uniforms Manager - Авторизация")
        self.geometry("450x600")
        self.configure(bg=COLORS['secondary'])
        self.resizable(False, False)
        
        self.center_window()
        self.setup_ui()
        self.after(100, self.check_connection)
    
    def center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')
    
    def check_connection(self):
        success, message = self.db.connect()
        if not success:
            messagebox.showerror(
                "Ошибка подключения",
                f"Не удалось подключиться к базе данных.\n\n"
                f"Проверьте:\n"
                f"1. Запущен ли SQL Server\n"
                f"2. Правильно ли указан сервер: {DB_CONFIG['server']}\n"
                f"3. Существует ли база данных {DB_CONFIG['database']}\n\n"
                f"Ошибка: {message}"
            )
    
    def setup_ui(self):
        main_frame = tk.Frame(self, bg=COLORS['white'], bd=1, relief=tk.RAISED)
        main_frame.place(relx=0.5, rely=0.5, anchor='center', width=380, height=520)
        
        title_frame = tk.Frame(main_frame, bg=COLORS['primary'], height=90)
        title_frame.pack(fill='x')
        title_frame.pack_propagate(False)
        
        title = tk.Label(title_frame, text="DPS", 
                        font=('Arial', 28, 'bold'),
                        bg=COLORS['primary'], fg=COLORS['white'])
        title.pack(pady=(15, 0))
        
        subtitle = tk.Label(title_frame, text="Uniforms Manager", 
                          font=('Arial', 12), 
                          bg=COLORS['primary'], fg=COLORS['white'])
        subtitle.pack()
        
        form_frame = tk.Frame(main_frame, bg=COLORS['white'], padx=30, pady=25)
        form_frame.pack(fill='both', expand=True)
        
        tk.Label(form_frame, text="Логин", 
                font=('Arial', 10), bg=COLORS['white'], 
                fg=COLORS['dark']).pack(anchor='w')
        
        self.login_entry = tk.Entry(form_frame, font=('Arial', 11), bd=1,
                                  relief=tk.SOLID, highlightthickness=1,
                                  highlightcolor=COLORS['primary'], 
                                  highlightbackground=COLORS['border'])
        self.login_entry.pack(fill='x', pady=(5, 15))
        
        tk.Label(form_frame, text="Пароль", 
                font=('Arial', 10), bg=COLORS['white'], 
                fg=COLORS['dark']).pack(anchor='w')
        
        self.password_entry = tk.Entry(form_frame, font=('Arial', 11), show='●',
                                     bd=1, relief=tk.SOLID, highlightthickness=1,
                                     highlightcolor=COLORS['primary'], 
                                     highlightbackground=COLORS['border'])
        self.password_entry.pack(fill='x', pady=(5, 15))
        
        tk.Label(form_frame, text="Код с картинки", 
                font=('Arial', 10), bg=COLORS['white'], 
                fg=COLORS['dark']).pack(anchor='w')
        
        self.captcha_widget = CaptchaWidget(form_frame, self.db, bg=COLORS['white'])
        self.captcha_widget.pack(pady=(5, 10))
        
        self.captcha_entry = tk.Entry(form_frame, font=('Arial', 11),
                                    bd=1, relief=tk.SOLID, highlightthickness=1,
                                    highlightcolor=COLORS['primary'], 
                                    highlightbackground=COLORS['border'])
        self.captcha_entry.pack(fill='x', pady=(5, 20))
        
        login_btn = tk.Button(form_frame, text="ВОЙТИ В СИСТЕМУ", 
                            font=('Arial', 11, 'bold'),
                            bg=COLORS['primary'], fg=COLORS['white'], 
                            bd=0, padx=20, pady=10,
                            cursor='hand2', command=self.login)
        login_btn.pack(fill='x', pady=(0, 12))
        
        register_frame = tk.Frame(form_frame, bg=COLORS['white'])
        register_frame.pack()
        
        tk.Label(register_frame, text="Нет аккаунта? ", 
                font=('Arial', 9), bg=COLORS['white'], 
                fg=COLORS['gray']).pack(side='left')
        
        register_link = tk.Label(register_frame, text="Регистрация", 
                               font=('Arial', 9, 'underline'),
                               bg=COLORS['white'], fg=COLORS['primary'], 
                               cursor='hand2')
        register_link.pack(side='left')
        register_link.bind('<Button-1>', lambda e: self.open_register())
        
        self.status_label = tk.Label(form_frame, text="", 
                                   font=('Arial', 9),
                                   bg=COLORS['white'], fg=COLORS['danger'])
        self.status_label.pack(pady=(10, 0))
    
    def login(self):
        login = self.login_entry.get().strip()
        password = self.password_entry.get()
        captcha = self.captcha_entry.get().strip()
        
        if not all([login, password, captcha]):
            self.status_label.config(text="Заполните все поля")
            return
        
        success, message = self.db.login(login, password, captcha)
        
        if success:
            self.destroy()
            app = MainApplication(self.db)
            app.run()
        else:
            self.status_label.config(text=message)
            self.captcha_widget.refresh_captcha()
            self.captcha_entry.delete(0, tk.END)
    
    def open_register(self):
        RegisterWindow(self.db)

# ==================== ОКНО РЕГИСТРАЦИИ ====================
class RegisterWindow(tk.Toplevel):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.title("DPS Uniforms Manager - Регистрация")
        self.geometry("420x650")
        self.configure(bg=COLORS['white'])
        self.resizable(False, False)
        
        self.center_window()
        self.setup_ui()
        self.grab_set()
    
    def center_window(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (420 // 2)
        y = (self.winfo_screenheight() // 2) - (650 // 2)
        self.geometry(f'+{x}+{y}')
    
    def setup_ui(self):
        title_frame = tk.Frame(self, bg=COLORS['primary'], height=70)
        title_frame.pack(fill='x')
        title_frame.pack_propagate(False)
        
        title = tk.Label(title_frame, text="Регистрация", 
                        font=('Arial', 20, 'bold'),
                        bg=COLORS['primary'], fg=COLORS['white'])
        title.pack(expand=True)
        
        form_frame = tk.Frame(self, bg=COLORS['white'], padx=30, pady=25)
        form_frame.pack(fill='both', expand=True)
        
        fields = [
            ("Логин *", "login_entry"),
            ("Пароль *", "password_entry", {'show': '●'}),
            ("Подтверждение пароля *", "confirm_entry", {'show': '●'}),
            ("ФИО *", "fio_entry"),
            ("Телефон", "phone_entry"),
            ("Email", "email_entry")
        ]
        
        self.entries = {}
        
        for i, field in enumerate(fields):
            label = tk.Label(form_frame, text=field[0], 
                           font=('Arial', 9, 'bold'),
                           bg=COLORS['white'], fg=COLORS['dark'], 
                           anchor='w')
            label.pack(fill='x', pady=(10 if i > 0 else 0, 2))
            
            entry_kwargs = {
                'font': ('Arial', 10), 
                'bd': 1, 
                'relief': tk.SOLID,
                'highlightthickness': 1, 
                'highlightcolor': COLORS['primary'],
                'highlightbackground': COLORS['border']
            }
            
            if len(field) > 2:
                entry_kwargs.update(field[2])
            
            entry = tk.Entry(form_frame, **entry_kwargs)
            entry.pack(fill='x')
            self.entries[field[1]] = entry
        
        tk.Label(form_frame, text="Код с картинки *", 
                font=('Arial', 9, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(fill='x', pady=(15, 2))
        
        self.captcha_widget = CaptchaWidget(form_frame, self.db, bg=COLORS['white'])
        self.captcha_widget.pack(pady=5)
        
        self.captcha_entry = tk.Entry(form_frame, font=('Arial', 10),
                                    bd=1, relief=tk.SOLID, highlightthickness=1,
                                    highlightcolor=COLORS['primary'], 
                                    highlightbackground=COLORS['border'])
        self.captcha_entry.pack(fill='x')
        
        register_btn = tk.Button(form_frame, text="ЗАРЕГИСТРИРОВАТЬСЯ",
                               font=('Arial', 11, 'bold'),
                               bg=COLORS['primary'], fg=COLORS['white'], 
                               bd=0, padx=20, pady=12,
                               cursor='hand2', command=self.register)
        register_btn.pack(fill='x', pady=(25, 10))
        
        self.status_label = tk.Label(form_frame, text="", 
                                   font=('Arial', 9),
                                   bg=COLORS['white'], fg=COLORS['danger'])
        self.status_label.pack()
    
    def register(self):
        data = {
            'login': self.entries['login_entry'].get().strip(),
            'password': self.entries['password_entry'].get(),
            'confirm': self.entries['confirm_entry'].get(),
            'fullname': self.entries['fio_entry'].get().strip(),
            'phone': self.entries['phone_entry'].get().strip(),
            'email': self.entries['email_entry'].get().strip(),
            'captcha': self.captcha_entry.get().strip()
        }
        
        if not all([data['login'], data['password'], data['confirm'], 
                   data['fullname'], data['captcha']]):
            self.status_label.config(text="Заполните обязательные поля (*)")
            return
        
        if data['password'] != data['confirm']:
            self.status_label.config(text="Пароли не совпадают")
            return
        
        if len(data['password']) < 6:
            self.status_label.config(text="Пароль должен быть не менее 6 символов")
            return
        
        success, message = self.db.register(
            data['login'], data['password'], data['fullname'],
            data['phone'], data['email'], data['captcha']
        )
        
        if success:
            messagebox.showinfo("Успех", "Регистрация прошла успешно!\nТеперь вы можете войти в систему.")
            self.destroy()
        else:
            self.status_label.config(text=message)
            self.captcha_widget.refresh_captcha()
            self.captcha_entry.delete(0, tk.END)

# ==================== ГЛАВНОЕ ОКНО ====================
class MainApplication:
    def __init__(self, db):
        self.db = db
        self.root = tk.Tk()
        self.root.title(f"DPS Uniforms Manager - {db.current_user['name']} ({db.current_user['role']})")
        self.root.geometry("1400x800")
        self.root.configure(bg=COLORS['light'])
        
        self.center_window()
        self.setup_ui()
        self.show_orders()
    
    def center_window(self):
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')
    
    def setup_ui(self):
        # Верхняя панель
        top_frame = tk.Frame(self.root, bg=COLORS['primary'], height=70)
        top_frame.pack(fill='x')
        top_frame.pack_propagate(False)
        
        title = tk.Label(top_frame, text="DPS UNIFORMS", 
                        font=('Arial', 20, 'bold'),
                        bg=COLORS['primary'], fg=COLORS['white'])
        title.pack(side='left', padx=30, pady=20)
        
        role_frame = tk.Frame(top_frame, bg=COLORS['primary_dark'], 
                            padx=15, pady=5, relief=tk.RAISED)
        role_frame.pack(side='left', padx=10)
        
        role_label = tk.Label(role_frame, text=self.db.current_user['role'].upper(),
                            font=('Arial', 11, 'bold'), 
                            bg=COLORS['primary_dark'], fg=COLORS['white'])
        role_label.pack()
        
        # Дата и время
        datetime_frame = tk.Frame(top_frame, bg=COLORS['primary'])
        datetime_frame.pack(side='right', padx=30)
        
        self.time_label = tk.Label(datetime_frame, 
                                 text=datetime.now().strftime('%d.%m.%Y %H:%M:%S'),
                                 font=('Arial', 10), bg=COLORS['primary'], fg=COLORS['white'])
        self.time_label.pack()
        self.update_time()
        
        user_frame = tk.Frame(top_frame, bg=COLORS['primary'])
        user_frame.pack(side='right', padx=20)
        
        user_name = tk.Label(user_frame, text=self.db.current_user['name'],
                           font=('Arial', 10), bg=COLORS['primary'], fg=COLORS['white'])
        user_name.pack()
        
        logout_btn = tk.Label(user_frame, text="Выход", 
                            font=('Arial', 9, 'underline'),
                            bg=COLORS['primary'], fg=COLORS['white'], 
                            cursor='hand2')
        logout_btn.pack()
        logout_btn.bind('<Button-1>', lambda e: self.logout())
        
        # Основной контент
        content_frame = tk.Frame(self.root, bg=COLORS['light'])
        content_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Левое меню
        menu_frame = tk.Frame(content_frame, bg=COLORS['white'], width=280, 
                            relief=tk.RAISED, bd=1)
        menu_frame.pack(side='left', fill='y', padx=(0, 20))
        menu_frame.pack_propagate(False)
        
        menu_title = tk.Label(menu_frame, text="ПРОИЗВОДСТВЕННОЕ УПРАВЛЕНИЕ",
                            font=('Arial', 11, 'bold'), 
                            bg=COLORS['secondary'], fg=COLORS['white'],
                            height=2)
        menu_title.pack(fill='x')
        
        # Пункты меню с иконками
        menu_items = [
            ("👥 Управление пользователями", self.show_users, ['admin']),
            ("📦 Производственные заказы", self.show_orders, ['admin', 'manager', 'worker']),
            ("📊 Склад материалов", self.show_materials, ['admin', 'manager', 'accountant']),
            ("👕 Каталог изделий", self.show_products, ['admin', 'manager', 'worker']),
            ("🧮 Калькулятор материалов", self.show_calculator, ['admin', 'manager']),
            ("📥 Приемка материалов", self.show_receiving, ['admin', 'manager', 'accountant']),
            ("📄 Печать отчетов", self.show_reports, ['admin', 'manager', 'accountant']),
            ("✅ Готовая продукция", self.show_ready_products, ['admin', 'manager']),
            ("📈 Аналитика", self.show_analytics, ['admin', 'manager']),
            ("ℹ️ О программе", self.show_about, ['admin', 'manager', 'worker', 'accountant'])
        ]
        
        for text, command, roles in menu_items:
            if self.db.current_user['role'] in roles:
                btn = tk.Button(menu_frame, text=text, font=('Arial', 10),
                              bg=COLORS['white'], fg=COLORS['dark'], 
                              bd=0, anchor='w', padx=20, pady=12, 
                              cursor='hand2', command=command)
                btn.pack(fill='x')
                btn.bind('<Enter>', lambda e, b=btn: b.configure(bg=COLORS['light']))
                btn.bind('<Leave>', lambda e, b=btn: b.configure(bg=COLORS['white']))
        
        # Правая область
        self.right_frame = tk.Frame(content_frame, bg=COLORS['white'], 
                                  relief=tk.RAISED, bd=1)
        self.right_frame.pack(side='right', fill='both', expand=True)
    
    def update_time(self):
        """Обновление времени на панели"""
        current_time = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
        self.time_label.config(text=current_time)
        self.root.after(1000, self.update_time)
    
    def clear_right_frame(self):
        for widget in self.right_frame.winfo_children():
            widget.destroy()
    
    # ========== О ПРОГРАММЕ ==========
    def show_about(self):
        """Информация о программе"""
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="О программе",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        about_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        about_frame.pack(fill='both', expand=True, padx=25, pady=20)
        
        # Логотип
        logo_frame = tk.Frame(about_frame, bg=COLORS['primary'], width=150, height=150)
        logo_frame.pack(pady=(0, 30))
        logo_frame.pack_propagate(False)
        
        tk.Label(logo_frame, text="DPS", 
                font=('Arial', 32, 'bold'),
                bg=COLORS['primary'], fg=COLORS['white']).pack(expand=True)
        
        # Информация
        info_text = f"""
DPS Uniforms Manager v2.0

Система управления производством спецодежды для ДПС

Разработано: 2024
Версия базы данных: {DB_CONFIG['database']}
Сервер: {DB_CONFIG['server']}

Текущий пользователь: {self.db.current_user['name']}
Роль: {self.db.current_user['role']}
ID пользователя: {self.db.current_user['id']}

Функционал:
• Управление пользователями и правами доступа
• Создание и управление производственными заказами
• Контроль склада материалов и готовой продукции
• Калькулятор потребности материалов
• Приемка материалов от поставщиков
• Отгрузка готовой продукции
• Формирование отчетов в TXT формате
• Аналитика производства
• Система капча для защиты от ботов

© 2024 Все права защищены
        """
        
        tk.Label(about_frame, text=info_text, 
                font=('Courier', 10), bg=COLORS['white'], 
                fg=COLORS['dark'], justify=tk.LEFT).pack()
        
        # Кнопка закрытия
        tk.Button(about_frame, text="Закрыть", 
                 font=('Arial', 10),
                 bg=COLORS['primary'], fg=COLORS['white'], 
                 bd=0, padx=30, pady=10,
                 cursor='hand2', command=lambda: self.show_orders()).pack(pady=30)
    
    # ========== УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ ==========
    def show_users(self):
        if self.db.current_user['role'] not in ['admin']:
            messagebox.showwarning("Доступ запрещен", 
                                 "Только администратор может управлять пользователями")
            return
        
        self.clear_right_frame()
        
        # Заголовок
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Управление пользователями системы",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(side='left')
        
        # Кнопка добавления
        add_btn = tk.Button(header_frame, text="+ Добавить пользователя",
                          font=('Arial', 10, 'bold'), 
                          bg=COLORS['success'], fg=COLORS['white'],
                          bd=0, padx=15, pady=8, cursor='hand2',
                          command=self.add_user_dialog)
        add_btn.pack(side='right', padx=(5, 0))
        
        refresh_btn = tk.Button(header_frame, text="🔄 Обновить",
                              font=('Arial', 10), 
                              bg=COLORS['light'], fg=COLORS['dark'],
                              bd=1, padx=15, pady=8, cursor='hand2',
                              command=self.show_users)
        refresh_btn.pack(side='right', padx=(5, 0))
        
        # Таблица пользователей
        table_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        table_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        columns = ('ID', 'Логин', 'ФИО', 'Роль', 'Статус', 'Email', 'Телефон', 'Дата регистрации')
        tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=20)
        
        col_widths = [50, 100, 200, 100, 80, 180, 120, 150]
        for col, width in zip(columns, col_widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor='center' if col in ['ID', 'Статус'] else 'w')
        
        v_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        h_scrollbar = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        
        # Контекстное меню
        context_menu = tk.Menu(self.root, tearoff=0)
        context_menu.add_command(label="Изменить роль", command=lambda: self.change_role_dialog(tree))
        context_menu.add_command(label="Заблокировать/Разблокировать", command=lambda: self.toggle_user_status(tree))
        context_menu.add_separator()
        context_menu.add_command(label="Удалить пользователя", command=lambda: self.delete_user_dialog(tree))
        
        def show_context_menu(event):
            item = tree.identify_row(event.y)
            if item:
                tree.selection_set(item)
                user = tree.item(item)['values']
                # Нельзя удалить/изменить себя
                if user[0] == self.db.current_user['id']:
                    context_menu.entryconfig("Удалить пользователя", state='disabled')
                    context_menu.entryconfig("Заблокировать/Разблокировать", state='disabled')
                else:
                    context_menu.entryconfig("Удалить пользователя", state='normal')
                    context_menu.entryconfig("Заблокировать/Разблокировать", state='normal')
                context_menu.post(event.x_root, event.y_root)
        
        tree.bind("<Button-3>", show_context_menu)
        
        # Загрузка данных
        users = self.db.get_users()
        for user in users:
            tree.insert('', tk.END, values=user)
    
    def add_user_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Добавление пользователя")
        dialog.geometry("450x550")
        dialog.configure(bg=COLORS['white'])
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text="Добавление нового пользователя", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(pady=(0, 20))
        
        # Логин
        tk.Label(frame, text="Логин *", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        login_entry = tk.Entry(frame, font=('Arial', 10), bd=1,
                             relief=tk.SOLID, highlightthickness=1,
                             highlightcolor=COLORS['primary'])
        login_entry.pack(fill='x', pady=(5, 15))
        
        # Пароль
        tk.Label(frame, text="Пароль *", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        password_entry = tk.Entry(frame, font=('Arial', 10), show='●',
                                bd=1, relief=tk.SOLID, highlightthickness=1,
                                highlightcolor=COLORS['primary'])
        password_entry.pack(fill='x', pady=(5, 15))
        
        # ФИО
        tk.Label(frame, text="ФИО *", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        fio_entry = tk.Entry(frame, font=('Arial', 10), bd=1,
                           relief=tk.SOLID, highlightthickness=1,
                           highlightcolor=COLORS['primary'])
        fio_entry.pack(fill='x', pady=(5, 15))
        
        # Роль
        tk.Label(frame, text="Роль *", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        roles = self.db.get_roles()
        role_var = tk.StringVar()
        role_combo = ttk.Combobox(frame, textvariable=role_var,
                                 font=('Arial', 10), width=30,
                                 values=[f"{r[1]} (ID: {r[0]})" for r in roles],
                                 state='readonly')
        role_combo.pack(fill='x', pady=(5, 15))
        if roles:
            role_combo.set(f"{roles[0][1]} (ID: {roles[0][0]})")
        
        # Телефон
        tk.Label(frame, text="Телефон", font=('Arial', 10),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        phone_entry = tk.Entry(frame, font=('Arial', 10), bd=1,
                             relief=tk.SOLID, highlightthickness=1,
                             highlightcolor=COLORS['primary'])
        phone_entry.pack(fill='x', pady=(5, 15))
        
        # Email
        tk.Label(frame, text="Email", font=('Arial', 10),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        email_entry = tk.Entry(frame, font=('Arial', 10), bd=1,
                             relief=tk.SOLID, highlightthickness=1,
                             highlightcolor=COLORS['primary'])
        email_entry.pack(fill='x', pady=(5, 20))
        
        def add_user():
            login = login_entry.get().strip()
            password = password_entry.get()
            fullname = fio_entry.get().strip()
            role_str = role_var.get()
            phone = phone_entry.get().strip()
            email = email_entry.get().strip()
            
            if not all([login, password, fullname, role_str]):
                messagebox.showwarning("Предупреждение", "Заполните обязательные поля (*)")
                return
            
            role_id = int(role_str.split('ID: ')[1].rstrip(')'))
            
            success, message = self.db.add_user(login, password, fullname, role_id, phone, email)
            
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_users()
            else:
                messagebox.showerror("Ошибка", message)
        
        btn_frame = tk.Frame(frame, bg=COLORS['white'])
        btn_frame.pack(fill='x', pady=(10, 0))
        
        tk.Button(btn_frame, text="Добавить", 
                 font=('Arial', 10, 'bold'),
                 bg=COLORS['success'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=8,
                 cursor='hand2', command=add_user).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Отмена", 
                 font=('Arial', 10),
                 bg=COLORS['light'], fg=COLORS['dark'], 
                 bd=1, padx=20, pady=8,
                 cursor='hand2', command=dialog.destroy).pack(side='left', padx=5)
    
    def change_role_dialog(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите пользователя")
            return
        
        user = tree.item(selected[0])['values']
        user_id = user[0]
        current_role = user[3]
        
        if user_id == self.db.current_user['id']:
            messagebox.showwarning("Предупреждение", "Нельзя изменить роль самому себе")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Изменение роли")
        dialog.geometry("400x250")
        dialog.configure(bg=COLORS['white'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text=f"Пользователь: {user[2]}", 
                font=('Arial', 11), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(0, 20))
        
        tk.Label(frame, text="Новая роль:", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        roles = self.db.get_roles()
        role_var = tk.StringVar()
        role_combo = ttk.Combobox(frame, textvariable=role_var,
                                 font=('Arial', 10), width=30,
                                 values=[f"{r[1]} (ID: {r[0]})" for r in roles],
                                 state='readonly')
        role_combo.pack(fill='x', pady=(5, 25))
        
        def update_role():
            role_str = role_var.get()
            if not role_str:
                messagebox.showwarning("Предупреждение", "Выберите роль")
                return
            
            role_id = int(role_str.split('ID: ')[1].rstrip(')'))
            success, message = self.db.update_user_role(user_id, role_id)
            
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_users()
            else:
                messagebox.showerror("Ошибка", message)
        
        tk.Button(frame, text="Изменить роль", 
                 font=('Arial', 10, 'bold'),
                 bg=COLORS['primary'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=8,
                 cursor='hand2', command=update_role).pack(pady=(0, 10))
    
    def toggle_user_status(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите пользователя")
            return
        
        user = tree.item(selected[0])['values']
        user_id = user[0]
        current_status = user[4]
        
        if user_id == self.db.current_user['id']:
            messagebox.showwarning("Предупреждение", "Нельзя заблокировать самого себя")
            return
        
        new_status = current_status != 'Активен'
        
        if messagebox.askyesno("Подтверждение", 
                              f"{'Заблокировать' if new_status else 'Разблокировать'} пользователя {user[2]}?"):
            success, message = self.db.update_user_status(user_id, not new_status)
            if success:
                messagebox.showinfo("Успех", message)
                self.show_users()
            else:
                messagebox.showerror("Ошибка", message)
    
    def delete_user_dialog(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите пользователя")
            return
        
        user = tree.item(selected[0])['values']
        user_id = user[0]
        user_name = user[2]
        
        if user_id == self.db.current_user['id']:
            messagebox.showwarning("Предупреждение", "Нельзя удалить самого себя")
            return
        
        if messagebox.askyesno("Подтверждение", 
                              f"Вы уверены, что хотите удалить пользователя {user_name}?\nЭто действие необратимо!"):
            success, message = self.db.delete_user(user_id)
            if success:
                messagebox.showinfo("Успех", message)
                self.show_users()
            else:
                messagebox.showerror("Ошибка", message)
    
    # ========== ПРОИЗВОДСТВЕННЫЕ ЗАКАЗЫ ==========
    def show_orders(self):
        self.clear_right_frame()
        
        # Заголовок
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Производственные заказы",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(side='left')
        
        # Кнопки
        if self.db.current_user['role'] in ['admin', 'manager']:
            add_btn = tk.Button(header_frame, text="+ Новый заказ",
                              font=('Arial', 10, 'bold'), 
                              bg=COLORS['success'], fg=COLORS['white'],
                              bd=0, padx=15, pady=8, cursor='hand2',
                              command=self.create_order_dialog)
            add_btn.pack(side='right', padx=(5, 0))
        
        refresh_btn = tk.Button(header_frame, text="🔄 Обновить",
                              font=('Arial', 10), 
                              bg=COLORS['light'], fg=COLORS['dark'],
                              bd=1, padx=15, pady=8, cursor='hand2',
                              command=self.show_orders)
        refresh_btn.pack(side='right', padx=(5, 0))
        
        # Таблица заказов
        table_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        table_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        columns = ('№', 'Изделие', 'Кол-во', 'Статус', 'Дата создания', 'Менеджер', 'Дедлайн', 'Дата выполнения')
        tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=20)
        
        col_widths = [50, 250, 80, 120, 140, 150, 100, 140]
        for col, width in zip(columns, col_widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor='center')
        
        v_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        h_scrollbar = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        
        # Контекстное меню для заказов
        context_menu = tk.Menu(self.root, tearoff=0)
        context_menu.add_command(label="📋 Подробнее о заказе", 
                               command=lambda: self.view_order_details(tree))
        context_menu.add_separator()
        context_menu.add_command(label="▶️ Начать производство", 
                               command=lambda: self.update_order_status(tree, 'в_производстве'))
        context_menu.add_command(label="✅ Завершить заказ", 
                               command=lambda: self.update_order_status(tree, 'готово'))
        context_menu.add_separator()
        context_menu.add_command(label="❌ Отменить заказ", 
                               command=lambda: self.cancel_order_dialog(tree))
        
        def show_context_menu(event):
            item = tree.identify_row(event.y)
            if item:
                tree.selection_set(item)
                order_values = tree.item(item)['values']
                if len(order_values) >= 4:
                    order_status = order_values[3]
                    context_menu.entryconfig("▶️ Начать производство", 
                                           state='normal' if order_status == 'Запланирован' else 'disabled')
                    context_menu.entryconfig("✅ Завершить заказ", 
                                           state='normal' if order_status == 'В производстве' else 'disabled')
                    context_menu.entryconfig("❌ Отменить заказ", 
                                           state='normal' if order_status not in ['Готово', 'Отменен'] else 'disabled')
                context_menu.post(event.x_root, event.y_root)
        
        tree.bind("<Button-3>", show_context_menu)
        tree.bind("<Double-1>", lambda e: self.view_order_details(tree))
        
        # Загрузка данных
        orders = self.db.get_all_orders()
        for order in orders:
            # order: ID, Product, Quantity, Status, StatusCode, Date, Manager, Deadline, CompletedDate, ProductID, Color, Price
            values = (order[0], order[1], order[2], order[3], order[5], order[6], order[7], order[8] or '-')
            
            if order[3] == 'Отменен':
                tree.insert('', tk.END, values=values, tags=('cancelled',))
            elif order[3] == 'Готово':
                tree.insert('', tk.END, values=values, tags=('completed',))
            elif order[3] == 'В производстве':
                tree.insert('', tk.END, values=values, tags=('in_progress',))
            else:
                tree.insert('', tk.END, values=values)
        
        tree.tag_configure('cancelled', background='#fee2e2')
        tree.tag_configure('completed', background='#dcfce7')
        tree.tag_configure('in_progress', background='#fff3cd')
    
    def view_order_details(self, tree):
        """Просмотр детальной информации о заказе - ИСПРАВЛЕНО"""
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите заказ")
            return
        
        order_item = tree.item(selected[0])['values']
        order_id = order_item[0]
        
        # Получаем детальную информацию о заказе
        order_details = self.db.get_order_details(order_id)
        
        if not order_details:
            messagebox.showerror("Ошибка", "Не удалось получить информацию о заказе")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Детали заказа №{order_id}")
        dialog.geometry("600x700")
        dialog.configure(bg=COLORS['white'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Центрирование окна
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (600 // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (700 // 2)
        dialog.geometry(f'+{x}+{y}')
        
        # Основной фрейм с прокруткой
        main_frame = tk.Frame(dialog, bg=COLORS['white'])
        main_frame.pack(fill='both', expand=True)
        
        canvas = tk.Canvas(main_frame, bg=COLORS['white'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=COLORS['white'])
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Контент
        frame = tk.Frame(scrollable_frame, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        # Заголовок
        tk.Label(frame, text=f"Заказ №{order_details[0]}", 
                font=('Arial', 18, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(0, 20))
        
        # Статус с цветом
        status_colors = {
            'Запланирован': COLORS['warning'],
            'В производстве': COLORS['primary'],
            'Готово': COLORS['success'],
            'Отменен': COLORS['danger']
        }
        status = order_details[6]
        status_color = status_colors.get(status, COLORS['gray'])
        
        status_frame = tk.Frame(frame, bg=status_color, padx=15, pady=8)
        status_frame.pack(anchor='w', pady=(0, 20))
        
        tk.Label(status_frame, text=f"Статус: {status}", 
                font=('Arial', 11, 'bold'),
                bg=status_color, fg=COLORS['white']).pack()
        
        # Информация об изделии
        info_frame = tk.Frame(frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        info_frame.pack(fill='x', pady=(0, 20))
        
        tk.Label(info_frame, text="Информация об изделии", 
                font=('Arial', 12, 'bold'), 
                bg=COLORS['light'], fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        info_items = [
            ("Наименование:", order_details[1]),
            ("Описание:", order_details[2] or 'Нет описания'),
            ("Цвет:", order_details[3]),
            ("Размерный ряд:", order_details[4]),
            ("Количество:", f"{order_details[5]} шт."),
            ("Цена за единицу:", f"{order_details[13]:,.2f} руб."),
            ("Общая стоимость:", f"{order_details[14]:,.2f} руб.")
        ]
        
        for label, value in info_items:
            item_frame = tk.Frame(info_frame, bg=COLORS['light'])
            item_frame.pack(fill='x', padx=15, pady=2)
            
            tk.Label(item_frame, text=label, 
                    font=('Arial', 10, 'bold'), 
                    bg=COLORS['light'], fg=COLORS['dark'], 
                    width=20, anchor='w').pack(side='left')
            
            tk.Label(item_frame, text=value, 
                    font=('Arial', 10), 
                    bg=COLORS['light'], fg=COLORS['gray'], 
                    anchor='w').pack(side='left', padx=(10, 0))
        
        # Информация о заказе
        order_frame = tk.Frame(frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        order_frame.pack(fill='x', pady=(0, 20))
        
        tk.Label(order_frame, text="Детали заказа", 
                font=('Arial', 12, 'bold'), 
                bg=COLORS['light'], fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        order_items = [
            ("Дата создания:", order_details[7]),
            ("Менеджер:", order_details[8]),
            ("Плановая дата:", order_details[9]),
            ("Фактическая дата:", order_details[10] or 'Не завершен'),
            ("Длительность:", f"{self.calculate_duration(order_details[7], order_details[10])}")
        ]
        
        for label, value in order_items:
            item_frame = tk.Frame(order_frame, bg=COLORS['light'])
            item_frame.pack(fill='x', padx=15, pady=2)
            
            tk.Label(item_frame, text=label, 
                    font=('Arial', 10, 'bold'), 
                    bg=COLORS['light'], fg=COLORS['dark'], 
                    width=20, anchor='w').pack(side='left')
            
            tk.Label(item_frame, text=value, 
                    font=('Arial', 10), 
                    bg=COLORS['light'], fg=COLORS['gray'], 
                    anchor='w').pack(side='left', padx=(10, 0))
        
        # История изменений (можно добавить позже)
        history_frame = tk.Frame(frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        history_frame.pack(fill='x', pady=(0, 20))
        
        tk.Label(history_frame, text="История заказа", 
                font=('Arial', 12, 'bold'), 
                bg=COLORS['light'], fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        history_text = f"""
• {order_details[7]} - Заказ создан менеджером {order_details[8]}
• {order_details[9]} - Плановая дата завершения
{ f'• {order_details[10]} - Заказ выполнен' if order_details[10] else '' }
        """
        
        tk.Label(history_frame, text=history_text, 
                font=('Arial', 10), 
                bg=COLORS['light'], fg=COLORS['gray'], 
                justify=tk.LEFT).pack(anchor='w', padx=15, pady=(0, 15))
        
        # Кнопки действий
        btn_frame = tk.Frame(frame, bg=COLORS['white'])
        btn_frame.pack(fill='x', pady=(20, 0))
        
        if status not in ['Готово', 'Отменен']:
            if status == 'Запланирован':
                tk.Button(btn_frame, text="▶️ Начать производство", 
                        font=('Arial', 10, 'bold'),
                        bg=COLORS['primary'], fg=COLORS['white'], 
                        bd=0, padx=20, pady=10,
                        cursor='hand2',
                        command=lambda: self.update_order_status_from_details(order_id, 'в_производстве', dialog)).pack(side='left', padx=5)
            
            if status == 'В производстве':
                tk.Button(btn_frame, text="✅ Завершить заказ", 
                        font=('Arial', 10, 'bold'),
                        bg=COLORS['success'], fg=COLORS['white'], 
                        bd=0, padx=20, pady=10,
                        cursor='hand2',
                        command=lambda: self.update_order_status_from_details(order_id, 'готово', dialog)).pack(side='left', padx=5)
            
            tk.Button(btn_frame, text="❌ Отменить заказ", 
                    font=('Arial', 10, 'bold'),
                    bg=COLORS['danger'], fg=COLORS['white'], 
                    bd=0, padx=20, pady=10,
                    cursor='hand2',
                    command=lambda: self.cancel_order_from_details(order_id, dialog)).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Закрыть", 
                 font=('Arial', 10),
                 bg=COLORS['light'], fg=COLORS['dark'], 
                 bd=1, padx=20, pady=10,
                 cursor='hand2', command=dialog.destroy).pack(side='right', padx=5)
    
    def calculate_duration(self, start_date, end_date):
        """Расчет длительности заказа"""
        if not end_date or end_date == 'Не завершен':
            return 'В процессе'
        try:
            # Простой расчет - можно улучшить
            return '5 дней'  # Заглушка
        except:
            return 'Неизвестно'
    
    def update_order_status_from_details(self, order_id, new_status, dialog):
        """Обновление статуса из окна деталей"""
        success, message = self.db.update_order_status(order_id, new_status)
        if success:
            messagebox.showinfo("Успех", message)
            dialog.destroy()
            self.show_orders()
        else:
            messagebox.showerror("Ошибка", message)
    
    def cancel_order_from_details(self, order_id, dialog):
        """Отмена заказа из окна деталей"""
        if messagebox.askyesno("Подтверждение", 
                              f"Вы уверены, что хотите отменить заказ №{order_id}?"):
            success, message = self.db.cancel_order(order_id)
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_orders()
            else:
                messagebox.showerror("Ошибка", message)
    
    def update_order_status(self, tree, new_status):
        selected = tree.selection()
        if not selected:
            return
        
        order = tree.item(selected[0])['values']
        order_id = order[0]
        
        status_map = {
            'в_производстве': 'В производстве',
            'готово': 'Готово'
        }
        
        if messagebox.askyesno("Подтверждение", 
                              f"Перевести заказ №{order_id} в статус '{status_map.get(new_status, new_status)}'?"):
            success, message = self.db.update_order_status(order_id, new_status)
            if success:
                messagebox.showinfo("Успех", message)
                self.show_orders()
            else:
                messagebox.showerror("Ошибка", message)
    
    def cancel_order_dialog(self, tree):
        selected = tree.selection()
        if not selected:
            return
        
        order = tree.item(selected[0])['values']
        order_id = order[0]
        
        if messagebox.askyesno("Подтверждение", 
                              f"Вы уверены, что хотите отменить заказ №{order_id}?"):
            success, message = self.db.cancel_order(order_id)
            if success:
                messagebox.showinfo("Успех", message)
                self.show_orders()
            else:
                messagebox.showerror("Ошибка", message)
    
    def create_order_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Создание производственного заказа")
        dialog.geometry("450x450")
        dialog.configure(bg=COLORS['white'])
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text="Создание нового заказа", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(pady=(0, 20))
        
        # Изделие
        tk.Label(frame, text="Изделие:", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        products = self.db.get_products()
        product_var = tk.StringVar()
        product_combo = ttk.Combobox(frame, textvariable=product_var,
                                   font=('Arial', 10), width=30,
                                   values=[p[1] for p in products],
                                   state='readonly')
        product_combo.pack(fill='x', pady=(5, 15))
        
        # Количество
        tk.Label(frame, text="Количество (шт.):", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        quantity_var = tk.IntVar(value=100)
        quantity_spin = tk.Spinbox(frame, from_=1, to=10000,
                                 textvariable=quantity_var,
                                 font=('Arial', 10))
        quantity_spin.pack(fill='x', pady=(5, 15))
        
        # Плановая дата
        tk.Label(frame, text="Плановая дата завершения:", 
                font=('Arial', 10, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        date_entry = DateEntry(frame, width=27, 
                             background=COLORS['primary'],
                             foreground=COLORS['white'], 
                             borderwidth=2,
                             date_pattern='yyyy-mm-dd')
        date_entry.pack(fill='x', pady=(5, 25))
        
        def calculate_and_create():
            product_name = product_var.get()
            if not product_name:
                messagebox.showwarning("Предупреждение", "Выберите изделие")
                return
            
            # Получаем ID продукта
            cursor = self.db.connection.cursor()
            cursor.execute("SELECT ProductID FROM Products WHERE ProductName = ?", (product_name,))
            product_id = cursor.fetchone()[0]
            
            quantity = quantity_var.get()
            plan_date = date_entry.get_date().strftime('%Y-%m-%d')
            
            # Проверяем наличие материалов
            materials = self.db.calculate_material_requirements(product_id, quantity)
            has_shortage = any(m[4] == 'Не хватает' for m in materials)
            
            if has_shortage:
                if not messagebox.askyesno("Недостаточно материалов", 
                                         "Для выполнения заказа недостаточно материалов на складе.\n"
                                         "Заказ будет создан со статусом 'Запланирован'.\n\n"
                                         "Продолжить?"):
                    return
            
            success, message = self.db.create_order(product_id, quantity, plan_date)
            
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_orders()
            else:
                messagebox.showerror("Ошибка", f"Не удалось создать заказ:\n{message}")
        
        # Кнопки
        btn_frame = tk.Frame(frame, bg=COLORS['white'])
        btn_frame.pack(fill='x', pady=(10, 0))
        
        tk.Button(btn_frame, text="Создать заказ", 
                 font=('Arial', 10, 'bold'),
                 bg=COLORS['success'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=8,
                 cursor='hand2', command=calculate_and_create).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Отмена", 
                 font=('Arial', 10),
                 bg=COLORS['light'], fg=COLORS['dark'], 
                 bd=1, padx=20, pady=8,
                 cursor='hand2', command=dialog.destroy).pack(side='left', padx=5)
    
    # ========== СКЛАД МАТЕРИАЛОВ ==========
    def show_materials(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Склад материалов",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(side='left')
        
        # Кнопка обновления
        refresh_btn = tk.Button(header_frame, text="🔄 Обновить",
                              font=('Arial', 10), 
                              bg=COLORS['light'], fg=COLORS['dark'],
                              bd=1, padx=15, pady=8, cursor='hand2',
                              command=self.show_materials)
        refresh_btn.pack(side='right')
        
        # Таблица материалов
        table_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        table_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        columns = ('ID', 'Материал', 'Количество', 'Ед. изм.', 'Цена', 'Мин. запас', 'Статус', 'Общая стоимость')
        tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=20)
        
        col_widths = [50, 250, 100, 80, 100, 100, 100, 120]
        for col, width in zip(columns, col_widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor='center' if col == 'ID' else 'w')
        
        v_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=v_scrollbar.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        
        # Контекстное меню
        context_menu = tk.Menu(self.root, tearoff=0)
        context_menu.add_command(label="Изменить минимальный запас", 
                               command=lambda: self.update_min_stock_dialog(tree))
        
        def show_context_menu(event):
            item = tree.identify_row(event.y)
            if item:
                tree.selection_set(item)
                context_menu.post(event.x_root, event.y_root)
        
        tree.bind("<Button-3>", show_context_menu)
        
        # Загрузка данных
        materials = self.db.get_materials_stock()
        total_value = 0
        for material in materials:
            tree.insert('', tk.END, values=material, 
                       tags=('low',) if material[6] == 'Недостаток' else ())
            try:
                total_value += float(material[7].replace(',', ''))
            except:
                pass
        
        tree.tag_configure('low', background='#fee2e2')
        
        # Итоговая информация
        info_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        info_frame.pack(fill='x', padx=25, pady=10)
        
        tk.Label(info_frame, text=f"Общая стоимость материалов на складе:", 
                font=('Arial', 11), bg=COLORS['white'], fg=COLORS['dark']).pack(side='left')
        
        tk.Label(info_frame, text=f"{total_value:,.2f} руб.", 
                font=('Arial', 11, 'bold'), bg=COLORS['white'], fg=COLORS['primary']).pack(side='left', padx=(10, 0))
        
        # Количество позиций с недостатком
        low_count = sum(1 for m in materials if m[6] == 'Недостаток')
        if low_count > 0:
            tk.Label(info_frame, text=f"⚠️ {low_count} позиций с недостатком", 
                    font=('Arial', 11), bg=COLORS['white'], fg=COLORS['danger']).pack(side='right')
    
    def update_min_stock_dialog(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showwarning("Предупреждение", "Выберите материал")
            return
        
        material = tree.item(selected[0])['values']
        material_id = material[0]
        material_name = material[1]
        current_min = material[5]
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Изменение минимального запаса")
        dialog.geometry("400x220")
        dialog.configure(bg=COLORS['white'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text=f"Материал: {material_name}", 
                font=('Arial', 11), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(0, 20))
        
        tk.Label(frame, text="Минимальный запас:", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        min_var = tk.DoubleVar(value=float(current_min.replace(',', '')))
        min_spin = tk.Spinbox(frame, from_=0, to=10000, 
                            textvariable=min_var,
                            font=('Arial', 10), width=15)
        min_spin.pack(anchor='w', pady=(5, 25))
        
        def update_min():
            new_min = min_var.get()
            success, message = self.db.update_min_stock(material_id, new_min)
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_materials()
            else:
                messagebox.showerror("Ошибка", message)
        
        tk.Button(frame, text="Сохранить", 
                 font=('Arial', 10, 'bold'),
                 bg=COLORS['primary'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=8,
                 cursor='hand2', command=update_min).pack()
    
    # ========== ПРИЕМКА МАТЕРИАЛОВ ==========
    def show_receiving(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Приемка материалов",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        # Основной контент
        content_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        content_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        # Левая часть - форма приемки
        form_frame = tk.Frame(content_frame, bg=COLORS['white'], relief=tk.RAISED, bd=1)
        form_frame.pack(side='left', fill='y', padx=(0, 20))
        
        form_inner = tk.Frame(form_frame, bg=COLORS['white'], padx=20, pady=20)
        form_inner.pack()
        
        tk.Label(form_inner, text="Оформление приемки", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(pady=(0, 20))
        
        # Поставщик
        tk.Label(form_inner, text="Поставщик *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        suppliers = self.db.get_suppliers()
        supplier_var = tk.StringVar()
        supplier_combo = ttk.Combobox(form_inner, textvariable=supplier_var,
                                    font=('Arial', 10), width=35,
                                    values=[f"{s[1]} (ID: {s[0]})" for s in suppliers],
                                    state='readonly')
        supplier_combo.pack(fill='x', pady=(5, 15))
        
        # Материал
        tk.Label(form_inner, text="Материал *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        materials = self.db.get_all_materials()
        material_var = tk.StringVar()
        material_combo = ttk.Combobox(form_inner, textvariable=material_var,
                                    font=('Arial', 10), width=35,
                                    values=[f"{m[1]} (ID: {m[0]})" for m in materials],
                                    state='readonly')
        material_combo.pack(fill='x', pady=(5, 15))
        
        # Количество
        tk.Label(form_inner, text="Количество *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        quantity_var = tk.DoubleVar(value=100)
        quantity_spin = tk.Spinbox(form_inner, from_=0.1, to=10000, 
                                 textvariable=quantity_var,
                                 font=('Arial', 10), width=15,
                                 increment=0.1)
        quantity_spin.pack(anchor='w', pady=(5, 15))
        
        # Цена
        tk.Label(form_inner, text="Цена за единицу *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        price_var = tk.DoubleVar(value=100)
        price_spin = tk.Spinbox(form_inner, from_=0.01, to=100000, 
                              textvariable=price_var,
                              font=('Arial', 10), width=15,
                              increment=10)
        price_spin.pack(anchor='w', pady=(5, 15))
        
        # Общая стоимость
        total_cost = quantity_var.get() * price_var.get()
        tk.Label(form_inner, text="Общая стоимость:", 
                font=('Arial', 10), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        total_label = tk.Label(form_inner, text=f"{total_cost:,.2f} руб.", 
                             font=('Arial', 12, 'bold'), 
                             bg=COLORS['white'], fg=COLORS['primary'])
        total_label.pack(anchor='w', pady=(5, 20))
        
        def update_total(*args):
            try:
                total = quantity_var.get() * price_var.get()
                total_label.config(text=f"{total:,.2f} руб.")
            except:
                pass
        
        quantity_var.trace('w', update_total)
        price_var.trace('w', update_total)
        
        def receive_materials():
            supplier_str = supplier_var.get()
            material_str = material_var.get()
            quantity = quantity_var.get()
            price = price_var.get()
            
            if not all([supplier_str, material_str, quantity, price]):
                messagebox.showwarning("Предупреждение", "Заполните все обязательные поля (*)")
                return
            
            supplier_id = int(supplier_str.split('ID: ')[1].rstrip(')'))
            material_id = int(material_str.split('ID: ')[1].rstrip(')'))
            
            success, message = self.db.receive_materials(supplier_id, material_id, quantity, price)
            
            if success:
                messagebox.showinfo("Успех", message)
                supplier_var.set('')
                material_var.set('')
                quantity_var.set(100)
                price_var.set(100)
                self.update_materials_info()
            else:
                messagebox.showerror("Ошибка", message)
        
        tk.Button(form_inner, text="Принять материалы", 
                 font=('Arial', 12, 'bold'),
                 bg=COLORS['success'], fg=COLORS['white'], 
                 bd=0, padx=30, pady=12,
                 cursor='hand2', command=receive_materials).pack(pady=(10, 0))
        
        # Правая часть - информация о материалах
        info_frame = tk.Frame(content_frame, bg=COLORS['white'], relief=tk.RAISED, bd=1)
        info_frame.pack(side='right', fill='both', expand=True)
        
        info_inner = tk.Frame(info_frame, bg=COLORS['white'], padx=20, pady=20)
        info_inner.pack(fill='both', expand=True)
        
        tk.Label(info_inner, text="Текущие остатки материалов", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(0, 15))
        
        # Таблица текущих остатков
        columns = ('Материал', 'Количество', 'Ед. изм.', 'Статус')
        self.materials_tree = ttk.Treeview(info_inner, columns=columns, show='headings', height=15)
        
        self.materials_tree.heading('Материал', text='Материал')
        self.materials_tree.heading('Количество', text='Количество')
        self.materials_tree.heading('Ед. изм.', text='Ед. изм.')
        self.materials_tree.heading('Статус', text='Статус')
        
        self.materials_tree.column('Материал', width=200)
        self.materials_tree.column('Количество', width=100)
        self.materials_tree.column('Ед. изм.', width=80)
        self.materials_tree.column('Статус', width=100)
        
        materials_scroll = ttk.Scrollbar(info_inner, orient=tk.VERTICAL, 
                                       command=self.materials_tree.yview)
        self.materials_tree.configure(yscrollcommand=materials_scroll.set)
        
        self.materials_tree.pack(side='left', fill='both', expand=True)
        materials_scroll.pack(side='right', fill='y')
        
        # Загружаем информацию о материалах
        self.update_materials_info()
    
    def update_materials_info(self):
        """Обновление информации о материалах в разделе приемки"""
        try:
            # Очищаем таблицу
            for item in self.materials_tree.get_children():
                self.materials_tree.delete(item)
            
            # Загружаем данные
            materials = self.db.get_materials_stock()
            for material in materials:
                # material: ID, Name, Quantity, Unit, Price, MinStock, Status, TotalValue
                values = (material[1], material[2], material[3], material[6])
                if material[6] == 'Недостаток':
                    self.materials_tree.insert('', tk.END, values=values, tags=('low',))
                else:
                    self.materials_tree.insert('', tk.END, values=values)
            
            self.materials_tree.tag_configure('low', background='#fee2e2')
        except Exception as e:
            print(f"Error updating materials info: {e}")
    
    # ========== КАТАЛОГ ИЗДЕЛИЙ ==========
    def show_products(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Каталог изделий",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        products = self.db.get_products()
        
        # Создаем Canvas с прокруткой для карточек
        canvas_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        canvas_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        canvas = tk.Canvas(canvas_frame, bg=COLORS['white'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=COLORS['white'])
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Карточки изделий
        for i, product in enumerate(products):
            # product: ID, Name, Color, Price, Description, SizeRange
            card = tk.Frame(scrollable_frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
            card.grid(row=i, column=0, padx=10, pady=10, sticky='ew')
            
            # Название
            name_label = tk.Label(card, text=product[1], 
                                font=('Arial', 14, 'bold'), 
                                bg=COLORS['light'], fg=COLORS['dark'])
            name_label.grid(row=0, column=0, padx=20, pady=(15, 5), sticky='w')
            
            # Характеристики
            details_frame = tk.Frame(card, bg=COLORS['light'])
            details_frame.grid(row=1, column=0, padx=20, pady=2, sticky='w')
            
            tk.Label(details_frame, text=f"Цвет: {product[2]}", 
                    font=('Arial', 10), bg=COLORS['light'], 
                    fg=COLORS['gray']).pack(side='left', padx=(0, 20))
            
            tk.Label(details_frame, text=f"Размеры: {product[5]}", 
                    font=('Arial', 10), bg=COLORS['light'], 
                    fg=COLORS['gray']).pack(side='left', padx=(0, 20))
            
            tk.Label(details_frame, text=f"Цена: {product[3]:,.2f} руб.", 
                    font=('Arial', 11, 'bold'), bg=COLORS['light'], 
                    fg=COLORS['primary']).pack(side='left')
            
            # Кнопка создания заказа
            if self.db.current_user['role'] in ['admin', 'manager']:
                def create_order_from_product(pid=product[0], pname=product[1]):
                    self.create_order_dialog_with_product(pid, pname)
                
                tk.Button(card, text="Создать заказ", 
                        font=('Arial', 9), bg=COLORS['success'], 
                        fg=COLORS['white'], bd=0, padx=15, pady=5,
                        cursor='hand2', 
                        command=create_order_from_product).grid(row=0, column=1, rowspan=2, 
                                                              padx=20, pady=10, sticky='e')
            
            card.grid_columnconfigure(0, weight=1)
        
        scrollable_frame.grid_columnconfigure(0, weight=1)
        
        canvas.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
    
    def create_order_dialog_with_product(self, product_id, product_name):
        """Создание заказа с предвыбранным продуктом"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Создание производственного заказа")
        dialog.geometry("450x400")
        dialog.configure(bg=COLORS['white'])
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text="Создание нового заказа", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(pady=(0, 20))
        
        # Изделие
        tk.Label(frame, text="Изделие:", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        tk.Label(frame, text=product_name, 
                font=('Arial', 11), bg=COLORS['white'], 
                fg=COLORS['dark']).pack(anchor='w', pady=(5, 15))
        
        # Количество
        tk.Label(frame, text="Количество (шт.):", font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        quantity_var = tk.IntVar(value=100)
        quantity_spin = tk.Spinbox(frame, from_=1, to=10000,
                                 textvariable=quantity_var,
                                 font=('Arial', 10))
        quantity_spin.pack(fill='x', pady=(5, 15))
        
        # Плановая дата
        tk.Label(frame, text="Плановая дата завершения:", 
                font=('Arial', 10, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        date_entry = DateEntry(frame, width=27, 
                             background=COLORS['primary'],
                             foreground=COLORS['white'], 
                             borderwidth=2,
                             date_pattern='yyyy-mm-dd')
        date_entry.pack(fill='x', pady=(5, 25))
        
        def create():
            quantity = quantity_var.get()
            plan_date = date_entry.get_date().strftime('%Y-%m-%d')
            
            # Проверяем наличие материалов
            materials = self.db.calculate_material_requirements(product_id, quantity)
            has_shortage = any(m[4] == 'Не хватает' for m in materials)
            
            if has_shortage:
                if not messagebox.askyesno("Недостаточно материалов", 
                                         "Для выполнения заказа недостаточно материалов на складе.\n"
                                         "Заказ будет создан со статусом 'Запланирован'.\n\n"
                                         "Продолжить?"):
                    return
            
            success, message = self.db.create_order(product_id, quantity, plan_date)
            
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_orders()
            else:
                messagebox.showerror("Ошибка", f"Не удалось создать заказ:\n{message}")
        
        # Кнопки
        btn_frame = tk.Frame(frame, bg=COLORS['white'])
        btn_frame.pack(fill='x', pady=(10, 0))
        
        tk.Button(btn_frame, text="Создать заказ", 
                 font=('Arial', 10, 'bold'),
                 bg=COLORS['success'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=8,
                 cursor='hand2', command=create).pack(side='left', padx=5)
        
        tk.Button(btn_frame, text="Отмена", 
                 font=('Arial', 10),
                 bg=COLORS['light'], fg=COLORS['dark'], 
                 bd=1, padx=20, pady=8,
                 cursor='hand2', command=dialog.destroy).pack(side='left', padx=5)
    
    # ========== КАЛЬКУЛЯТОР МАТЕРИАЛОВ ==========
    def show_calculator(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Калькулятор материалов",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        # Форма расчета
        calc_frame = tk.Frame(self.right_frame, bg=COLORS['white'], 
                            relief=tk.RAISED, bd=1)
        calc_frame.pack(fill='x', padx=25, pady=10)
        
        form_frame = tk.Frame(calc_frame, bg=COLORS['white'], padx=25, pady=25)
        form_frame.pack()
        
        # Выбор изделия
        tk.Label(form_frame, text="Изделие:", 
                font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).grid(row=0, column=0, 
                                                          sticky='w', padx=5, pady=5)
        
        products = self.db.get_products()
        self.product_var = tk.StringVar()
        product_combo = ttk.Combobox(form_frame, textvariable=self.product_var,
                                   font=('Arial', 10), width=35,
                                   values=[p[1] for p in products],
                                   state='readonly')
        product_combo.grid(row=0, column=1, padx=5, pady=5)
        
        # Количество
        tk.Label(form_frame, text="Количество (шт.):", 
                font=('Arial', 10, 'bold'),
                bg=COLORS['white'], fg=COLORS['dark']).grid(row=1, column=0, 
                                                          sticky='w', padx=5, pady=5)
        
        self.quantity_var = tk.IntVar(value=100)
        quantity_spin = tk.Spinbox(form_frame, from_=1, to=10000, 
                                 textvariable=self.quantity_var,
                                 font=('Arial', 10), width=15)
        quantity_spin.grid(row=1, column=1, sticky='w', padx=5, pady=5)
        
        # Кнопка расчета
        calc_btn = tk.Button(form_frame, text="Рассчитать потребность", 
                           font=('Arial', 10, 'bold'),
                           bg=COLORS['primary'], fg=COLORS['white'], 
                           bd=0, padx=25, pady=10,
                           cursor='hand2', command=self.calculate_materials)
        calc_btn.grid(row=2, column=0, columnspan=2, pady=20)
        
        # Таблица результатов
        self.result_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        self.result_frame.pack(fill='both', expand=True, padx=25, pady=10)
    
    def calculate_materials(self):
        for widget in self.result_frame.winfo_children():
            widget.destroy()
        
        product_name = self.product_var.get()
        if not product_name:
            messagebox.showwarning("Предупреждение", "Выберите изделие")
            return
        
        quantity = self.quantity_var.get()
        
        # Получаем ID продукта
        cursor = self.db.connection.cursor()
        cursor.execute("SELECT ProductID FROM Products WHERE ProductName = ?", (product_name,))
        product_id = cursor.fetchone()[0]
        
        # Расчет
        materials = self.db.calculate_material_requirements(product_id, quantity)
        
        if not materials:
            tk.Label(self.result_frame, 
                    text="Нет данных о нормах расхода для данного изделия",
                    font=('Arial', 11), 
                    bg=COLORS['white'], fg=COLORS['gray']).pack(pady=20)
            return
        
        # Заголовок
        tk.Label(self.result_frame, 
                text=f"Потребность в материалах для {product_name} ({quantity} шт.)",
                font=('Arial', 12, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(0, 15))
        
        # Таблица
        columns = ('Материал', 'Требуется', 'В наличии', 'Ед. изм.', 'Статус', 'Стоимость', 'Требуется докупить')
        tree = ttk.Treeview(self.result_frame, columns=columns, show='headings', height=8)
        
        col_widths = [250, 100, 100, 80, 100, 120, 120]
        for col, width in zip(columns, col_widths):
            tree.heading(col, text=col)
            tree.column(col, width=width)
        
        total_cost = 0
        total_required_cost = 0
        
        for material in materials:
            values = list(material)
            tree.insert('', tk.END, values=values, 
                       tags=('low',) if material[4] == 'Не хватает' else ())
            try:
                total_cost += float(material[5].replace(',', ''))
                total_required_cost += float(material[6].replace(',', ''))
            except:
                pass
        
        tree.tag_configure('low', background='#fee2e2')
        tree.pack(fill='x', pady=(0, 15))
        
        # Итоговая информация
        info_frame = tk.Frame(self.result_frame, bg=COLORS['white'])
        info_frame.pack(fill='x')
        
        tk.Label(info_frame, text=f"Общая стоимость материалов:", 
                font=('Arial', 11), bg=COLORS['white'], fg=COLORS['dark']).grid(row=0, column=0, sticky='w')
        tk.Label(info_frame, text=f"{total_cost:,.2f} руб.", 
                font=('Arial', 11, 'bold'), bg=COLORS['white'], fg=COLORS['primary']).grid(row=0, column=1, padx=(10, 30))
        
        tk.Label(info_frame, text=f"Требуется докупить:", 
                font=('Arial', 11), bg=COLORS['white'], fg=COLORS['dark']).grid(row=0, column=2, sticky='w')
        tk.Label(info_frame, text=f"{total_required_cost:,.2f} руб.", 
                font=('Arial', 11, 'bold'), bg=COLORS['white'], fg=COLORS['danger']).grid(row=0, column=3, padx=(10, 0))
    
    # ========== ГОТОВАЯ ПРОДУКЦИЯ ==========
    def show_ready_products(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Готовая продукция на складе",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(side='left')
        
        # Кнопка отгрузки
        if self.db.current_user['role'] in ['admin', 'manager']:
            ship_btn = tk.Button(header_frame, text="📦 Отгрузить продукцию",
                               font=('Arial', 10, 'bold'), 
                               bg=COLORS['warning'], fg=COLORS['white'],
                               bd=0, padx=15, pady=8, cursor='hand2',
                               command=self.ship_products_dialog)
            ship_btn.pack(side='right', padx=(5, 0))
        
        refresh_btn = tk.Button(header_frame, text="🔄 Обновить",
                              font=('Arial', 10), 
                              bg=COLORS['light'], fg=COLORS['dark'],
                              bd=1, padx=15, pady=8, cursor='hand2',
                              command=self.show_ready_products)
        refresh_btn.pack(side='right', padx=(5, 0))
        
        # Таблица готовой продукции
        table_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        table_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        columns = ('ID', 'Изделие', 'Цвет', 'Количество', 'Цена', 'Общая стоимость', 'Последнее обновление')
        tree = ttk.Treeview(table_frame, columns=columns, show='headings', height=15)
        
        col_widths = [50, 250, 100, 100, 120, 150, 140]
        for col, width in zip(columns, col_widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor='center' if col == 'ID' else 'w')
        
        v_scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=v_scrollbar.set)
        
        tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        
        # Загрузка данных
        products = self.db.get_ready_products()
        total_value = 0
        for product in products:
            tree.insert('', tk.END, values=product)
            try:
                total_value += float(product[5].replace(',', ''))
            except:
                pass
        
        # Итог
        total_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        total_frame.pack(fill='x', padx=25, pady=20)
        
        tk.Label(total_frame, text=f"Общая стоимость готовой продукции на складе:",
                font=('Arial', 11, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(side='left')
        
        tk.Label(total_frame, text=f"{total_value:,.2f} руб.",
                font=('Arial', 11, 'bold'), 
                bg=COLORS['white'], fg=COLORS['primary']).pack(side='left', padx=(10, 0))
        
        tk.Label(total_frame, text=f"Всего единиц: {sum(int(p[3]) for p in products)} шт.",
                font=('Arial', 11), 
                bg=COLORS['white'], fg=COLORS['gray']).pack(side='right')
    
    def ship_products_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Отгрузка готовой продукции")
        dialog.geometry("450x350")
        dialog.configure(bg=COLORS['white'])
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = tk.Frame(dialog, bg=COLORS['white'], padx=30, pady=30)
        frame.pack(fill='both', expand=True)
        
        tk.Label(frame, text="Отгрузка продукции", 
                font=('Arial', 14, 'bold'), 
                bg=COLORS['white'], fg=COLORS['dark']).pack(pady=(0, 20))
        
        # Выбор продукции
        tk.Label(frame, text="Изделие *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        products = self.db.get_ready_products()
        product_var = tk.StringVar()
        product_combo = ttk.Combobox(frame, textvariable=product_var,
                                   font=('Arial', 10), width=35,
                                   values=[f"{p[1]} (ID: {p[0]})" for p in products],
                                   state='readonly')
        product_combo.pack(fill='x', pady=(5, 15))
        
        # Информация о наличии
        def update_availability(*args):
            prod_str = product_var.get()
            if prod_str:
                prod_id = int(prod_str.split('ID: ')[1].rstrip(')'))
                for p in products:
                    if p[0] == prod_id:
                        available_label.config(text=f"Доступно: {p[3]} шт.")
                        max_quantity = int(p[3])
                        quantity_spin.config(to=max_quantity)
                        if quantity_var.get() > max_quantity:
                            quantity_var.set(max_quantity)
                        break
        
        available_label = tk.Label(frame, text="", font=('Arial', 10),
                                 bg=COLORS['white'], fg=COLORS['gray'])
        available_label.pack(anchor='w', pady=(0, 15))
        product_var.trace('w', update_availability)
        
        # Количество
        tk.Label(frame, text="Количество для отгрузки *", 
                font=('Arial', 10, 'bold'), bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w')
        
        quantity_var = tk.IntVar(value=1)
        quantity_spin = tk.Spinbox(frame, from_=1, to=10000,
                                 textvariable=quantity_var,
                                 font=('Arial', 10), width=15)
        quantity_spin.pack(anchor='w', pady=(5, 25))
        
        def ship():
            product_str = product_var.get()
            quantity = quantity_var.get()
            
            if not product_str or not quantity:
                messagebox.showwarning("Предупреждение", "Заполните все поля")
                return
            
            product_id = int(product_str.split('ID: ')[1].rstrip(')'))
            
            success, message = self.db.ship_products(product_id, quantity)
            
            if success:
                messagebox.showinfo("Успех", message)
                dialog.destroy()
                self.show_ready_products()
            else:
                messagebox.showerror("Ошибка", message)
        
        tk.Button(frame, text="Выполнить отгрузку", 
                 font=('Arial', 11, 'bold'),
                 bg=COLORS['warning'], fg=COLORS['white'], 
                 bd=0, padx=20, pady=10,
                 cursor='hand2', command=ship).pack(pady=(10, 0))
    
    # ========== ОТЧЕТЫ В TXT ==========
    def show_reports(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Печать отчетов (TXT)",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        reports_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        reports_frame.pack(fill='both', expand=True, padx=25, pady=20)
        
        report_buttons = [
            ("📊 Отчет по производственным заказам", self.save_production_report_txt),
            ("📦 Отчет по складу материалов", self.save_materials_report_txt),
            ("📈 Отчет по готовой продукции", self.save_products_report_txt),
            ("📉 Отчет по расходу материалов", self.save_consumption_report_txt)
        ]
        
        for text, command in report_buttons:
            card = tk.Frame(reports_frame, bg=COLORS['light'], 
                          relief=tk.RAISED, bd=1, padx=20, pady=20)
            card.pack(fill='x', pady=10)
            
            tk.Label(card, text=text, 
                    font=('Arial', 12), bg=COLORS['light'], 
                    fg=COLORS['dark']).pack(anchor='w')
            
            tk.Label(card, text="Формат: TXT", 
                    font=('Arial', 9), bg=COLORS['light'], 
                    fg=COLORS['gray']).pack(anchor='w', pady=(5, 10))
            
            tk.Button(card, text="Сохранить отчет", 
                     font=('Arial', 10), bg=COLORS['primary'], 
                     fg=COLORS['white'], bd=0, padx=20, pady=8,
                     cursor='hand2', command=command).pack(anchor='e')
    
    def save_production_report_txt(self):
        """Сохранение отчета по производственным заказам в TXT"""
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
                initialfile=f"production_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            
            if not filename:
                return
            
            orders = self.db.get_production_report()
            
            if not orders:
                messagebox.showwarning("Нет данных", "Нет данных для формирования отчета")
                return
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 100 + "\n")
                f.write(" " * 35 + "ОТЧЕТ ПО ПРОИЗВОДСТВЕННЫМ ЗАКАЗАМ\n")
                f.write("=" * 100 + "\n\n")
                
                f.write(f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
                f.write(f"Пользователь: {self.db.current_user['name']} ({self.db.current_user['role']})\n\n")
                
                f.write("-" * 100 + "\n")
                f.write(f"{'№':<5} {'Изделие':<25} {'Кол-во':<10} {'Статус':<15} "
                       f"{'Дата':<15} {'Менеджер':<20} {'План':<12} {'Факт':<12} {'Сумма':<12}\n")
                f.write("-" * 100 + "\n")
                
                total_sum = 0
                for order in orders:
                    f.write(f"{order[0]:<5} {order[1][:25]:<25} {order[2]:<10} {order[3]:<15} "
                           f"{order[4]:<15} {order[5][:20]:<20} {order[6]:<12} "
                           f"{order[7] if order[7] else '-':<12} {order[10]:<12}\n")
                    try:
                        total_sum += float(order[10].replace(',', ''))
                    except:
                        pass
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ИТОГО:':<75} {total_sum:,.2f} руб.\n")
                f.write("=" * 100 + "\n")
                
                # Статистика
                f.write("\n\nСТАТИСТИКА:\n")
                f.write("-" * 50 + "\n")
                
                total_orders = len(orders)
                completed = sum(1 for o in orders if o[3] == 'Готов')
                in_progress = sum(1 for o in orders if o[3] == 'В производстве')
                planned = sum(1 for o in orders if o[3] == 'Запланирован')
                cancelled = sum(1 for o in orders if o[3] == 'Отменен')
                
                f.write(f"Всего заказов: {total_orders}\n")
                f.write(f"Выполнено: {completed}\n")
                f.write(f"В производстве: {in_progress}\n")
                f.write(f"Запланировано: {planned}\n")
                f.write(f"Отменено: {cancelled}\n")
                
                f.write("\n" + "=" * 100 + "\n")
                f.write("Конец отчета\n")
                f.write("=" * 100 + "\n")
            
            messagebox.showinfo("Успех", f"Отчет сохранен:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить отчет:\n{str(e)}")
    
    def save_materials_report_txt(self):
        """Сохранение отчета по складу материалов в TXT"""
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
                initialfile=f"materials_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            
            if not filename:
                return
            
            materials = self.db.get_materials_stock()
            
            if not materials:
                messagebox.showwarning("Нет данных", "Нет данных для формирования отчета")
                return
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 100 + "\n")
                f.write(" " * 35 + "ОТЧЕТ ПО СКЛАДУ МАТЕРИАЛОВ\n")
                f.write("=" * 100 + "\n\n")
                
                f.write(f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
                f.write(f"Пользователь: {self.db.current_user['name']} ({self.db.current_user['role']})\n\n")
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ID':<5} {'Материал':<30} {'Количество':<12} {'Ед.изм':<8} "
                       f"{'Цена':<12} {'Мин.запас':<12} {'Статус':<12} {'Сумма':<12}\n")
                f.write("-" * 100 + "\n")
                
                total_value = 0
                low_stock_items = []
                
                for m in materials:
                    f.write(f"{m[0]:<5} {m[1][:30]:<30} {m[2]:<12} {m[3]:<8} "
                           f"{m[4]:<12} {m[5]:<12} {m[6]:<12} {m[7]:<12}\n")
                    try:
                        total_value += float(m[7].replace(',', ''))
                        if m[6] == 'Недостаток':
                            low_stock_items.append(m[1])
                    except:
                        pass
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ИТОГО:':<75} {total_value:,.2f} руб.\n")
                f.write("=" * 100 + "\n")
                
                # Информация о недостатке
                if low_stock_items:
                    f.write("\n\nВНИМАНИЕ! НЕДОСТАТОК МАТЕРИАЛОВ:\n")
                    f.write("-" * 50 + "\n")
                    for item in low_stock_items:
                        f.write(f"• {item}\n")
                
                f.write("\n" + "=" * 100 + "\n")
                f.write("Конец отчета\n")
                f.write("=" * 100 + "\n")
            
            messagebox.showinfo("Успех", f"Отчет сохранен:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить отчет:\n{str(e)}")
    
    def save_products_report_txt(self):
        """Сохранение отчета по готовой продукции в TXT"""
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
                initialfile=f"products_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            
            if not filename:
                return
            
            products = self.db.get_ready_products()
            
            if not products:
                messagebox.showwarning("Нет данных", "Нет данных для формирования отчета")
                return
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 100 + "\n")
                f.write(" " * 35 + "ОТЧЕТ ПО ГОТОВОЙ ПРОДУКЦИИ\n")
                f.write("=" * 100 + "\n\n")
                
                f.write(f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
                f.write(f"Пользователь: {self.db.current_user['name']} ({self.db.current_user['role']})\n\n")
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ID':<5} {'Изделие':<30} {'Цвет':<15} {'Кол-во':<10} "
                       f"{'Цена':<12} {'Сумма':<15} {'Обновлено':<20}\n")
                f.write("-" * 100 + "\n")
                
                total_value = 0
                total_quantity = 0
                
                for p in products:
                    f.write(f"{p[0]:<5} {p[1][:30]:<30} {p[2]:<15} {p[3]:<10} "
                           f"{p[4]:<12} {p[5]:<15} {p[6]:<20}\n")
                    try:
                        total_value += float(p[5].replace(',', ''))
                        total_quantity += int(p[3])
                    except:
                        pass
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ИТОГО:':<60} {total_quantity:<10} {total_value:,.2f} руб.\n")
                f.write("=" * 100 + "\n")
                
                f.write("\n" + "=" * 100 + "\n")
                f.write("Конец отчета\n")
                f.write("=" * 100 + "\n")
            
            messagebox.showinfo("Успех", f"Отчет сохранен:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить отчет:\n{str(e)}")
    
    def save_consumption_report_txt(self):
        """Сохранение отчета по расходу материалов в TXT"""
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
                initialfile=f"consumption_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            )
            
            if not filename:
                return
            
            consumption = self.db.get_materials_consumption_report()
            
            if not consumption:
                messagebox.showwarning("Нет данных", "Нет данных о расходе материалов")
                return
            
            with open(filename, 'w', encoding='utf-8') as f:
                f.write("=" * 100 + "\n")
                f.write(" " * 35 + "ОТЧЕТ ПО РАСХОДУ МАТЕРИАЛОВ\n")
                f.write("=" * 100 + "\n\n")
                
                f.write(f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
                f.write(f"Пользователь: {self.db.current_user['name']} ({self.db.current_user['role']})\n\n")
                
                f.write("-" * 100 + "\n")
                f.write(f"{'Материал':<30} {'Израсходовано':<15} {'Ед.изм':<10} "
                       f"{'Сумма':<15} {'Кол-во заказов':<15} {'Средний расход':<15}\n")
                f.write("-" * 100 + "\n")
                
                total_cost = 0
                
                for c in consumption:
                    f.write(f"{c[0][:30]:<30} {c[1]:<15} {c[2]:<10} "
                           f"{c[3]:<15} {c[4]:<15} {c[5]:<15}\n")
                    try:
                        total_cost += float(c[3].replace(',', ''))
                    except:
                        pass
                
                f.write("-" * 100 + "\n")
                f.write(f"{'ИТОГО:':<55} {total_cost:,.2f} руб.\n")
                f.write("=" * 100 + "\n")
                
                f.write("\n" + "=" * 100 + "\n")
                f.write("Конец отчета\n")
                f.write("=" * 100 + "\n")
            
            messagebox.showinfo("Успех", f"Отчет сохранен:\n{filename}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить отчет:\n{str(e)}")
    
    # ========== АНАЛИТИКА ==========
    def show_analytics(self):
        self.clear_right_frame()
        
        header_frame = tk.Frame(self.right_frame, bg=COLORS['white'], height=70)
        header_frame.pack(fill='x', padx=25, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        title = tk.Label(header_frame, text="Аналитика производства",
                        font=('Arial', 16, 'bold'), 
                        bg=COLORS['white'], fg=COLORS['dark'])
        title.pack(anchor='w')
        
        # Получаем статистику
        orders = self.db.get_all_orders()
        materials = self.db.get_materials_stock()
        products = self.db.get_ready_products()
        
        # Создаем карточки со статистикой
        stats_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        stats_frame.pack(fill='x', padx=25, pady=20)
        
        # Статистика по заказам
        orders_card = tk.Frame(stats_frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        orders_card.pack(side='left', fill='both', expand=True, padx=(0, 10))
        
        tk.Label(orders_card, text="Производственные заказы", 
                font=('Arial', 12, 'bold'), bg=COLORS['light'], 
                fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        total_orders = len(orders)
        completed = sum(1 for o in orders if o[3] == 'Готово')
        in_progress = sum(1 for o in orders if o[3] == 'В производстве')
        planned = sum(1 for o in orders if o[3] == 'Запланирован')
        cancelled = sum(1 for o in orders if o[3] == 'Отменен')
        
        stats = [
            f"Всего заказов: {total_orders}",
            f"Выполнено: {completed}",
            f"В производстве: {in_progress}",
            f"Запланировано: {planned}",
            f"Отменено: {cancelled}"
        ]
        
        for stat in stats:
            tk.Label(orders_card, text=stat, font=('Arial', 10), 
                    bg=COLORS['light'], fg=COLORS['gray']).pack(anchor='w', padx=15, pady=2)
        
        # Статистика по материалам
        materials_card = tk.Frame(stats_frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        materials_card.pack(side='left', fill='both', expand=True, padx=(10, 0))
        
        tk.Label(materials_card, text="Склад материалов", 
                font=('Arial', 12, 'bold'), bg=COLORS['light'], 
                fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        total_materials = len(materials)
        low_stock = sum(1 for m in materials if m[6] == 'Недостаток')
        
        total_value = 0
        for m in materials:
            try:
                total_value += float(m[7].replace(',', ''))
            except:
                pass
        
        stats = [
            f"Всего позиций: {total_materials}",
            f"Недостаток: {low_stock}",
            f"Общая стоимость: {total_value:,.2f} руб."
        ]
        
        for stat in stats:
            tk.Label(materials_card, text=stat, font=('Arial', 10), 
                    bg=COLORS['light'], fg=COLORS['gray']).pack(anchor='w', padx=15, pady=2)
        
        # Статистика по готовой продукции
        products_card = tk.Frame(stats_frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
        products_card.pack(side='left', fill='both', expand=True, padx=(10, 0))
        
        tk.Label(products_card, text="Готовая продукция", 
                font=('Arial', 12, 'bold'), bg=COLORS['light'], 
                fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(15, 10))
        
        total_products = len(products)
        total_quantity = sum(int(p[3]) for p in products)
        
        total_product_value = 0
        for p in products:
            try:
                total_product_value += float(p[5].replace(',', ''))
            except:
                pass
        
        stats = [
            f"Видов изделий: {total_products}",
            f"Всего единиц: {total_quantity} шт.",
            f"Общая стоимость: {total_product_value:,.2f} руб."
        ]
        
        for stat in stats:
            tk.Label(products_card, text=stat, font=('Arial', 10), 
                    bg=COLORS['light'], fg=COLORS['gray']).pack(anchor='w', padx=15, pady=2)
        
        # Дополнительная аналитика
        analytics_frame = tk.Frame(self.right_frame, bg=COLORS['white'])
        analytics_frame.pack(fill='both', expand=True, padx=25, pady=10)
        
        # Самые популярные изделия
        if orders:
            tk.Label(analytics_frame, text="Статистика по изделиям:", 
                    font=('Arial', 12, 'bold'), 
                    bg=COLORS['white'], fg=COLORS['dark']).pack(anchor='w', pady=(20, 10))
            
            product_stats = {}
            for o in orders:
                product_name = o[1]
                if product_name not in product_stats:
                    product_stats[product_name] = {'total': 0, 'quantity': 0}
                product_stats[product_name]['total'] += 1
                product_stats[product_name]['quantity'] += o[2]
            
            sorted_products = sorted(product_stats.items(), 
                                   key=lambda x: x[1]['quantity'], 
                                   reverse=True)[:5]
            
            for product, stats in sorted_products:
                prod_frame = tk.Frame(analytics_frame, bg=COLORS['light'], relief=tk.RAISED, bd=1)
                prod_frame.pack(fill='x', pady=5)
                
                tk.Label(prod_frame, text=f"• {product}", 
                        font=('Arial', 11, 'bold'), 
                        bg=COLORS['light'], fg=COLORS['dark']).pack(anchor='w', padx=15, pady=(10, 2))
                
                tk.Label(prod_frame, 
                        text=f"Заказов: {stats['total']} | Всего произведено: {stats['quantity']} шт.", 
                        font=('Arial', 10), bg=COLORS['light'], 
                        fg=COLORS['gray']).pack(anchor='w', padx=15, pady=(0, 10))
    
    # ========== ВЫХОД ==========
    def logout(self):
        if messagebox.askyesno("Выход", "Вы действительно хотите выйти?"):
            self.root.destroy()
            login_window = LoginWindow()
            login_window.mainloop()
    
    def run(self):
        self.root.mainloop()

# ==================== ТОЧКА ВХОДА ====================
def main():
    try:
        import pyodbc
        from tkcalendar import DateEntry
    except ImportError as e:
        messagebox.showerror(
            "Ошибка импорта",
            f"Не удалось импортировать модуль: {e}\n\n"
            f"Установите зависимости:\n"
            f"pip install pyodbc tkcalendar"
        )
        sys.exit(1)
    
    try:
        app = LoginWindow()
        app.mainloop()
    except Exception as e:
        messagebox.showerror("Критическая ошибка", f"Произошла ошибка:\n{str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()