from flask import flash
# from app import db

class BaseView:
    # def __init__(self):
        # self.session = db.session

    def commit(self):
        """Закоммитить изменения в базе данных."""
        try:
            self.session.commit()
        except Exception as e:
            self.session.rollback()
            flash(f"Database commit failed: {str(e)}", 'danger')

    def delete(self, model, model_id):
        """Удалить запись по ID."""
        obj = model.query.get(model_id)
        if obj:
            try:
                self.session.delete(obj)
                self.commit()
            except Exception as e:
                flash(f"Error deleting record: {str(e)}", 'danger')
        else:
            flash("Record not found", 'danger')

    def get_or_404(self, model, model_id):
        """Получить объект по ID или вернуть ошибку 404."""
        return model.query.get_or_404(model_id)
