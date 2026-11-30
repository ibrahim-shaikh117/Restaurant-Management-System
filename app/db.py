import os
from psycopg.rows import dict_row
import psycopg as ps

def get_conn():
    return ps.connect(os.environ["DATABASE_URI"], row_factory=dict_row)


