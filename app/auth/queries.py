from app.db import get_conn

# Checking if Admin Exists
def admin_exist():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM users WHERE role = 'admin' LIMIT 1"
        ).fetchone()
    return row is not None

#Getting USer info from Username
def get_user_by_username(username):
    with get_conn() as conn: 
        return conn.execute(
            "SELECT id, username, full_name, password_hash, role, is_active FROM users where username = %s", (username,)
        ).fetchone()


#Getting User info from Id
def get_user_by_id(user_id):
    with get_conn() as conn: 
            return conn.execute(
                "SELECT id, username, full_name, role, is_active FROM users where id = %s", (int(user_id),),
            ).fetchone()

#Getting Staff List

def list_staff():
     with get_conn() as conn:
          return conn.execute(
               "SELECT id, username, full_name, role, is_active, created_at FROM users WHERE role <> 'admin' ORDER BY is_active DESC, role, full_name"
          ).fetchall()


#Create Staff Function
def create_staff(username, full_name, password_hash, role, created_by):
     with get_conn() as conn:
          return conn.execute(
               "INSERT INTO users(username, full_name, password_hash, role, created_by) VALUES(%s, %s, %s, %s, %s)", 
               (username, full_name, password_hash, role, created_by),
          )

#Activating or deactivating user
def set_staff_active(user_id, active):
    with get_conn() as conn:
         cur = conn.execute(
              "UPDATE users SET is_active = %s where id = %s AND role <> 'admin'", 
              (active, user_id),
         )
         return cur.rowcount