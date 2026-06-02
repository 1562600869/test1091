import sqlite3
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta

DB_PATH = 'gym.db'
BELT_SEQUENCE = ['白', '黄', '橙', '绿', '蓝', '红', '黑']
VALID_BELTS = BELT_SEQUENCE[:]
VALID_STATUSES = ['在籍', '停训', '退出']
VALID_AWARDS = ['金', '银', '铜', '参与']


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if not os.path.exists(DB_PATH):
        conn = get_db()
        with open('schema.sql', 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
        conn.commit()
        conn.close()


def dict_from_row(row):
    return dict(row) if row else None


def rows_to_dicts(rows):
    return [dict_from_row(r) for r in rows]


def json_response(handler, data, status=200):
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Access-Control-Allow-Origin', '*')
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))


def read_body(handler):
    length = int(handler.headers.get('Content-Length', 0))
    body = handler.rfile.read(length)
    return json.loads(body.decode('utf-8')) if body else {}


class RequestHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        try:
            if path == '/' or path == '/index.html':
                self.serve_html()
            elif path == '/api/students':
                self.get_students()
            elif path == '/api/students/top5':
                self.get_top5_students()
            elif path.startswith('/api/students/'):
                student_id = path.split('/')[-1]
                self.get_student(student_id)
            elif path == '/api/packages':
                self.get_packages()
            elif path == '/api/checkins':
                self.get_checkins(params)
            elif path == '/api/promotions':
                self.get_promotions(params)
            elif path == '/api/competitions':
                self.get_competitions(params)
            else:
                json_response(self, {'error': 'Not found'}, 404)
        except Exception as e:
            json_response(self, {'error': str(e)}, 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = read_body(self)
            if path == '/api/students':
                self.create_student(data)
            elif path == '/api/packages':
                self.create_package(data)
            elif path == '/api/student-packages':
                self.buy_package(data)
            elif path == '/api/checkins':
                self.checkin(data)
            elif path == '/api/promotions':
                self.promote(data)
            elif path == '/api/competitions':
                self.create_competition(data)
            else:
                json_response(self, {'error': 'Not found'}, 404)
        except Exception as e:
            json_response(self, {'error': str(e)}, 500)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = read_body(self)
            if path.startswith('/api/students/'):
                student_id = path.split('/')[-1]
                self.update_student(student_id, data)
            elif path.startswith('/api/packages/'):
                package_id = path.split('/')[-1]
                self.update_package(package_id, data)
            else:
                json_response(self, {'error': 'Not found'}, 404)
        except Exception as e:
            json_response(self, {'error': str(e)}, 500)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path.startswith('/api/students/'):
                student_id = path.split('/')[-1]
                self.delete_student(student_id)
            elif path.startswith('/api/packages/'):
                package_id = path.split('/')[-1]
                self.delete_package(package_id)
            else:
                json_response(self, {'error': 'Not found'}, 404)
        except Exception as e:
            json_response(self, {'error': str(e)}, 500)

    def serve_html(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        with open('index.html', 'r', encoding='utf-8') as f:
            self.wfile.write(f.read().encode('utf-8'))

    def get_students(self):
        conn = get_db()
        rows = conn.execute('SELECT * FROM students ORDER BY created_at DESC').fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def get_student(self, student_id):
        conn = get_db()
        row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        conn.close()
        if row:
            json_response(self, dict_from_row(row))
        else:
            json_response(self, {'error': 'Student not found'}, 404)

    def get_top5_students(self):
        now = datetime.now()
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        start_str = start_of_month.strftime('%Y-%m-%d %H:%M:%S')

        conn = get_db()
        rows = conn.execute('''
            SELECT s.id, s.nickname, s.belt, s.phone, COUNT(c.id) as checkin_count
            FROM students s
            LEFT JOIN checkins c ON s.id = c.student_id
            WHERE c.checkin_date >= ?
            GROUP BY s.id
            ORDER BY checkin_count DESC
            LIMIT 5
        ''', (start_str,)).fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def create_student(self, data):
        nickname = data.get('nickname', '').strip()
        phone = data.get('phone', '').strip()
        belt = data.get('belt', '白')
        status = data.get('status', '在籍')

        if not nickname or not phone:
            return json_response(self, {'error': '昵称和手机不能为空'}, 400)
        if belt not in VALID_BELTS:
            return json_response(self, {'error': '无效的腰带级别'}, 400)
        if status not in VALID_STATUSES:
            return json_response(self, {'error': '无效的状态'}, 400)

        conn = get_db()
        try:
            cur = conn.execute(
                'INSERT INTO students (nickname, phone, belt, status) VALUES (?, ?, ?, ?)',
                (nickname, phone, belt, status)
            )
            conn.commit()
            student_id = cur.lastrowid
            row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
            conn.close()
            json_response(self, dict_from_row(row), 201)
        except sqlite3.IntegrityError:
            conn.close()
            json_response(self, {'error': '手机号已存在'}, 400)

    def update_student(self, student_id, data):
        nickname = data.get('nickname', '').strip()
        phone = data.get('phone', '').strip()
        belt = data.get('belt')
        status = data.get('status')

        if not nickname or not phone:
            return json_response(self, {'error': '昵称和手机不能为空'}, 400)
        if belt and belt not in VALID_BELTS:
            return json_response(self, {'error': '无效的腰带级别'}, 400)
        if status and status not in VALID_STATUSES:
            return json_response(self, {'error': '无效的状态'}, 400)

        conn = get_db()
        existing = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not existing:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        try:
            conn.execute(
                'UPDATE students SET nickname = ?, phone = ?, belt = COALESCE(?, belt), status = COALESCE(?, status) WHERE id = ?',
                (nickname, phone, belt, status, student_id)
            )
            conn.commit()
            row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
            conn.close()
            json_response(self, dict_from_row(row))
        except sqlite3.IntegrityError:
            conn.close()
            json_response(self, {'error': '手机号已存在'}, 400)

    def delete_student(self, student_id):
        conn = get_db()
        existing = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not existing:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        conn.execute('DELETE FROM checkins WHERE student_id = ?', (student_id,))
        conn.execute('DELETE FROM student_packages WHERE student_id = ?', (student_id,))
        conn.execute('DELETE FROM promotions WHERE student_id = ?', (student_id,))
        conn.execute('DELETE FROM competitions WHERE student_id = ?', (student_id,))
        conn.execute('DELETE FROM students WHERE id = ?', (student_id,))
        conn.commit()
        conn.close()
        json_response(self, {'message': '删除成功'})

    def get_packages(self):
        conn = get_db()
        rows = conn.execute('SELECT * FROM packages ORDER BY created_at DESC').fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def create_package(self, data):
        name = data.get('name', '').strip()
        hours = data.get('hours')
        price = data.get('price')

        if not name or not hours or not price:
            return json_response(self, {'error': '请填写套餐名、课时和价格'}, 400)
        if not isinstance(hours, int) or hours <= 0:
            return json_response(self, {'error': '课时必须是正整数'}, 400)
        if not isinstance(price, int) or price < 0:
            return json_response(self, {'error': '价格必须是非负整数（单位：分）'}, 400)

        conn = get_db()
        cur = conn.execute(
            'INSERT INTO packages (name, hours, price) VALUES (?, ?, ?)',
            (name, hours, price)
        )
        conn.commit()
        package_id = cur.lastrowid
        row = conn.execute('SELECT * FROM packages WHERE id = ?', (package_id,)).fetchone()
        conn.close()
        json_response(self, dict_from_row(row), 201)

    def update_package(self, package_id, data):
        name = data.get('name', '').strip()
        hours = data.get('hours')
        price = data.get('price')

        if not name or not hours or not price:
            return json_response(self, {'error': '请填写套餐名、课时和价格'}, 400)
        if not isinstance(hours, int) or hours <= 0:
            return json_response(self, {'error': '课时必须是正整数'}, 400)
        if not isinstance(price, int) or price < 0:
            return json_response(self, {'error': '价格必须是非负整数（单位：分）'}, 400)

        conn = get_db()
        existing = conn.execute('SELECT * FROM packages WHERE id = ?', (package_id,)).fetchone()
        if not existing:
            conn.close()
            return json_response(self, {'error': '套餐不存在'}, 404)

        conn.execute(
            'UPDATE packages SET name = ?, hours = ?, price = ? WHERE id = ?',
            (name, hours, price, package_id)
        )
        conn.commit()
        row = conn.execute('SELECT * FROM packages WHERE id = ?', (package_id,)).fetchone()
        conn.close()
        json_response(self, dict_from_row(row))

    def delete_package(self, package_id):
        conn = get_db()
        existing = conn.execute('SELECT * FROM packages WHERE id = ?', (package_id,)).fetchone()
        if not existing:
            conn.close()
            return json_response(self, {'error': '套餐不存在'}, 404)

        conn.execute('DELETE FROM student_packages WHERE package_id = ?', (package_id,))
        conn.execute('DELETE FROM packages WHERE id = ?', (package_id,))
        conn.commit()
        conn.close()
        json_response(self, {'message': '删除成功'})

    def buy_package(self, data):
        student_id = data.get('student_id')
        package_id = data.get('package_id')

        if not student_id or not package_id:
            return json_response(self, {'error': '请选择学员和套餐'}, 400)

        conn = get_db()
        student = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not student:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        package = conn.execute('SELECT * FROM packages WHERE id = ?', (package_id,)).fetchone()
        if not package:
            conn.close()
            return json_response(self, {'error': '套餐不存在'}, 404)

        conn.execute(
            'INSERT INTO student_packages (student_id, package_id) VALUES (?, ?)',
            (student_id, package_id)
        )
        conn.execute(
            'UPDATE students SET remaining_hours = remaining_hours + ? WHERE id = ?',
            (package['hours'], student_id)
        )
        conn.commit()

        row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        conn.close()
        json_response(self, dict_from_row(row))

    def checkin(self, data):
        student_id = data.get('student_id')

        if not student_id:
            return json_response(self, {'error': '请选择学员'}, 400)

        conn = get_db()
        student = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not student:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        if student['status'] != '在籍':
            conn.close()
            return json_response(self, {'error': f'学员状态为{student["status"]}，无法签到'}, 400)

        cur = conn.execute(
            'UPDATE students SET remaining_hours = remaining_hours - 1 WHERE id = ? AND remaining_hours > 0',
            (student_id,)
        )
        if cur.rowcount == 0:
            conn.close()
            return json_response(self, {'error': '课时不足，请先购买套餐'}, 400)

        conn.execute('INSERT INTO checkins (student_id) VALUES (?)', (student_id,))
        conn.commit()

        row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        conn.close()
        json_response(self, {'message': '签到成功', 'student': dict_from_row(row)})

    def get_checkins(self, params):
        student_id = params.get('student_id', [None])[0]
        conn = get_db()
        if student_id:
            rows = conn.execute('''
                SELECT c.*, s.nickname
                FROM checkins c
                JOIN students s ON c.student_id = s.id
                WHERE c.student_id = ?
                ORDER BY c.checkin_date DESC
            ''', (student_id,)).fetchall()
        else:
            rows = conn.execute('''
                SELECT c.*, s.nickname
                FROM checkins c
                JOIN students s ON c.student_id = s.id
                ORDER BY c.checkin_date DESC
                LIMIT 100
            ''').fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def promote(self, data):
        student_id = data.get('student_id')
        new_belt = data.get('new_belt')
        promotion_date = data.get('promotion_date')

        if not student_id or not new_belt:
            return json_response(self, {'error': '请选择学员和新级别'}, 400)
        if new_belt not in VALID_BELTS:
            return json_response(self, {'error': '无效的腰带级别'}, 400)

        conn = get_db()
        student = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not student:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        old_belt = student['belt']
        if old_belt not in BELT_SEQUENCE:
            conn.close()
            return json_response(self, {'error': f'当前级别{old_belt}不在预定义序列中，数据异常'}, 400)

        old_index = BELT_SEQUENCE.index(old_belt)
        new_index = BELT_SEQUENCE.index(new_belt)
        if new_index <= old_index:
            conn.close()
            return json_response(self, {'error': f'新级别必须高于当前级别（当前：{old_belt}，索引：{old_index}；目标：{new_belt}，索引：{new_index}）'}, 400)

        date_to_use = promotion_date or datetime.now().strftime('%Y-%m-%d')

        conn.execute(
            'INSERT INTO promotions (student_id, old_belt, new_belt, promotion_date) VALUES (?, ?, ?, ?)',
            (student_id, old_belt, new_belt, date_to_use)
        )
        conn.execute('UPDATE students SET belt = ? WHERE id = ?', (new_belt, student_id))
        conn.commit()

        row = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        conn.close()
        json_response(self, {'message': '晋升成功', 'student': dict_from_row(row)})

    def get_promotions(self, params):
        student_id = params.get('student_id', [None])[0]
        conn = get_db()
        if student_id:
            rows = conn.execute('''
                SELECT p.*, s.nickname
                FROM promotions p
                JOIN students s ON p.student_id = s.id
                WHERE p.student_id = ?
                ORDER BY p.promotion_date DESC
            ''', (student_id,)).fetchall()
        else:
            rows = conn.execute('''
                SELECT p.*, s.nickname
                FROM promotions p
                JOIN students s ON p.student_id = s.id
                ORDER BY p.promotion_date DESC
                LIMIT 100
            ''').fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def create_competition(self, data):
        name = data.get('name', '').strip()
        competition_date = data.get('competition_date')
        student_id = data.get('student_id')
        award = data.get('award')

        if not name or not competition_date or not student_id or not award:
            return json_response(self, {'error': '请填写完整信息'}, 400)
        if award not in VALID_AWARDS:
            return json_response(self, {'error': '无效的获奖情况'}, 400)

        conn = get_db()
        student = conn.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
        if not student:
            conn.close()
            return json_response(self, {'error': '学员不存在'}, 404)

        cur = conn.execute(
            'INSERT INTO competitions (name, competition_date, student_id, award) VALUES (?, ?, ?, ?)',
            (name, competition_date, student_id, award)
        )
        conn.commit()
        comp_id = cur.lastrowid
        row = conn.execute('''
            SELECT c.*, s.nickname
            FROM competitions c
            JOIN students s ON c.student_id = s.id
            WHERE c.id = ?
        ''', (comp_id,)).fetchone()
        conn.close()
        json_response(self, dict_from_row(row), 201)

    def get_competitions(self, params):
        student_id = params.get('student_id', [None])[0]
        conn = get_db()
        if student_id:
            rows = conn.execute('''
                SELECT c.*, s.nickname
                FROM competitions c
                JOIN students s ON c.student_id = s.id
                WHERE c.student_id = ?
                ORDER BY c.competition_date DESC
            ''', (student_id,)).fetchall()
        else:
            rows = conn.execute('''
                SELECT c.*, s.nickname
                FROM competitions c
                JOIN students s ON c.student_id = s.id
                ORDER BY c.competition_date DESC
                LIMIT 100
            ''').fetchall()
        conn.close()
        json_response(self, rows_to_dicts(rows))

    def log_message(self, format, *args):
        pass


def main():
    init_db()
    server = HTTPServer(('localhost', 7182), RequestHandler)
    print('拳馆学员管理系统已启动')
    print('访问 http://localhost:7182')
    print('按 Ctrl+C 停止服务器')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.server_close()


if __name__ == '__main__':
    main()
