from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Boolean, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    telegram_id = Column(Integer, primary_key=True)
    authed = Column(Boolean, default=False)  # ✅ Лучше использовать Boolean
    fio = Column(String(100))  # ✅ Увеличил длину для ФИО
    tg_uname = Column(String(50))
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    # Один пользователь -> Много решений (One-to-Many)
    solutions = relationship("Solution", back_populates="user", cascade="all, delete-orphan")
    
    # Один пользователь -> Много тикетов (One-to-Many)
    tickets = relationship("Ticket", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(id={self.telegram_id}, name='{self.fio}', admin={self.is_admin})>"
    
    # Методы для удобства работы
    def get_active_tickets(self):
        """Получить активные тикеты пользователя"""
        return [t for t in self.tickets if t.status != 'closed']
    
    def get_solutions_by_status(self, status=None):
        """Получить решения пользователя с фильтром по статусу"""
        if status is not None:
            return [s for s in self.solutions if s.verdict == status]
        return self.solutions

class Solution(Base):
    __tablename__ = "solutions"
    
    id = Column(Integer, primary_key=True)
    error = Column(String(100))
    file_path = Column(String(500))  # Путь к основному файлу решения
    code = Column(Text)  # ✅ Добавил поле для хранения кода (если нужно)
    jury_comment = Column(Text)
    verdict = Column(Integer, default=0)
    points = Column(Integer, default=0)
    max_points = Column(Integer, default=100)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Many-to-One: Много решений -> Один пользователь
    user = relationship("User", back_populates="solutions", cascade="all, delete-orphan")

    # One-to-Many: Одно решение -> Много файлов (если нужны доп. файлы)
    documents = relationship("Document", back_populates="solution", cascade="all, delete-orphan")
    
    # One-to-Many: Одно решение -> Много комментариев жюри (если нужна история)
    comments = relationship("SolutionComment", back_populates="solution", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Solution(id={self.id}, user={self.user_id}, points={self.points}/{self.max_points})>"
    
    @property
    def status(self):
        """Человекочитаемый статус решения"""
        statuses = {
            0: "Принято на сервере",
            1: "На проверке",
            2: "Проверено экпертами, не оценено",
            3: "Проверено экпертами, оценено",
            4: "Ошибка чтения файла"
        }
        return statuses.get(self.verdict, "Неизвестно")
    
    def add_document(self, file_obj, description=""):
        """Добавить дополнительный файл к решению"""
        doc = Document()
        doc.save_file(file_obj)
        doc.description = description
        doc.solution_id = self.id
        return doc

class Document(Base):
    __tablename__ = 'documents'
    
    id = Column(Integer, primary_key=True)
    file_path = Column(String(500))
    original_filename = Column(String(255))
    file_size = Column(Integer)
    description = Column(String(500))  # Описание файла
    solution_id = Column(Integer, ForeignKey('solutions.id'), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.now)
    
    # Many-to-One: Много файлов -> Одно решение
    solution = relationship("Solution", back_populates="documents", cascade="all, delete-orphan")
    
    @property
    def full_path(self):
        """Полный путь к файлу"""
        if self.file_path and os.path.isabs(self.file_path):
            return self.file_path
        return os.path.join('/uploads', self.file_path) if self.file_path else None
    
    def save_file(self, file_obj, upload_dir='/uploads'):
        """Сохраняет файл и записывает путь"""
        import uuid
        import os
        
        # Создаем директорию, если не существует
        os.makedirs(upload_dir, exist_ok=True)
        
        # Генерируем уникальное имя
        filename, ext = os.path.splitext(file_obj.filename)
        unique_filename = f"{uuid.uuid4()}{ext}"
        
        # Сохраняем файл
        filepath = os.path.join(upload_dir, unique_filename)
        
        # Если file_obj - это werkzeug FileStorage или подобное
        if hasattr(file_obj, 'save'):
            file_obj.save(filepath)
        elif hasattr(file_obj, 'read'):
            # Если это файловый объект
            with open(filepath, 'wb') as f:
                f.write(file_obj.read())
        else:
            raise ValueError("Не поддерживаемый тип файла")
        
        # Сохраняем информацию
        self.file_path = unique_filename
        self.original_filename = file_obj.filename
        self.file_size = os.path.getsize(filepath)
    
    def delete_file(self):
        """Удаляет файл с диска"""
        if self.full_path and os.path.exists(self.full_path):
            os.remove(self.full_path)
    
    def __repr__(self):
        return f"<Document(id={self.id}, filename='{self.original_filename}', size={self.file_size})>"

class SolutionComment(Base):
    __tablename__ = "solution_comments"
    
    id = Column(Integer, primary_key=True)
    solution_id = Column(Integer, ForeignKey('solutions.id'), nullable=False, index=True)
    comment = Column(Text)
    author_id = Column(Integer, ForeignKey('users.telegram_id'))
    created_at = Column(DateTime, default=datetime.now)
    
    # Связи
    solution = relationship("Solution", back_populates="comments", cascade="all, delete-orphan")
    author = relationship("User")
    
    def __repr__(self):
        return f"<SolutionComment(id={self.id}, solution={self.solution_id})>"

class Ticket(Base):
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False, index=True)
    subject = Column(String(200))  # Тема тикета
    status = Column(String(20), default='открыт')  # открыт, в работе, закрыт
    priority = Column(Integer, default=1)  # 1=низкий, 2=средний, 3=высокий
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # Many-to-One: Много тикетов -> Один пользователь
    user = relationship("User", back_populates="tickets")
    
    # One-to-Many: Один тикет -> Много сообщений
    messages = relationship("TicketMessage", back_populates="ticket", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Ticket(id={self.id}, user={self.user_id}, status='{self.status}')>"
    
    @property
    def last_message(self):
        """Последнее сообщение в тикете"""
        if self.messages:
            return sorted(self.messages, key=lambda m: m.created_at, reverse=True)[0]
        return None

    def close(self):
        self.status = "закрыт"

class TicketMessage(Base):
    __tablename__ = "ticket_messages"
    
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False)
    message = Column(Text)
    is_from_support = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    # Связи
    ticket = relationship("Ticket", back_populates="messages")
    user = relationship("User")
    
    def __repr__(self):
        return f"<TicketMessage(id={self.id}, ticket={self.ticket_id}, from_support={self.is_from_support})>"

# Утилиты для работы с БД
def init_db(db_url='sqlite:///bot_database.db'):
    """Инициализация базы данных"""
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()

# Пример использования
if __name__ == "__main__":
    # Инициализация БД
    session = init_db()
    
    # Создание пользователя
    user1 = User(
        telegram_id=123456789,
        fio="Иванов Иван Иванович",
        tg_uname="@ivanov",
        is_admin=False
    )
    session.add(user1)
    
    # Добавление нескольких решений для пользователя
    solution1 = Solution(
        error="Ошибка компиляции",
        file_path="/uploads/solution1.py",
        user=user1
    )
    
    solution2 = Solution(
        error="Превышено время выполнения",
        file_path="/uploads/solution2.cpp",
        user=user1
    )
    
    session.add_all([solution1, solution2])
    session.commit()
    
    # Получение всех решений пользователя
    user_solutions = session.query(User).filter_by(telegram_id=123456789).first().solutions
    print(f"У пользователя {len(user_solutions)} решений:")
    for sol in user_solutions:
        print(f"  - Решение #{sol.id}: {sol.error}")
    
    # Создание тикета
    ticket = Ticket(
        subject="Проблема с задачей",
        user=user1
    )
    
    # Добавление сообщений в тикет
    msg1 = TicketMessage(
        message="Не могу понять условие задачи",
        user=user1,
        ticket=ticket
    )
    
    msg2 = TicketMessage(
        message="Разъяснил условие в ЛС",
        user=user1,
        ticket=ticket,
        is_from_support=True
    )
    
    ticket.close()
    
    session.add_all([ticket, msg1, msg2])
    session.commit()
    
    # Статистика пользователя
    print(f"\nСтатистика пользователя {user1.fio}:")
    print(f"  Всего решений: {len(user1.solutions)}")
    print(f"  Активных тикетов: {len(user1.get_active_tickets())}")
    
    print(f"Тикеты пользователя {user1.fio}:")
    for ticket in user1.tickets:
        # вывести все сообщения (от пользователя пометить меткой "C:", от поддержки пометить меткой "S:")
        print(f"  - Тикет #{ticket.id}: {ticket.subject}, статус: {ticket.status}")
        for msg in ticket.messages:
            if msg.is_from_support:
                print(f"       S: {msg.message}")
            else:
                print(f"       C: {msg.message}")

    session.close()