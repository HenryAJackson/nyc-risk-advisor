from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import json
from datetime import datetime
import hashlib
import os
from functools import wraps

app = Flask(__name__)
app.secret_key = os.urandom(24)
CORS(app)

# Database connection helper
def get_db():
    conn = sqlite3.connect('nyc_risk.db')
    conn.row_factory = sqlite3.Row
    return conn

# Authentication decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Authentication required'}), 401
        return f(*args, **kwargs)
    return decorated_function

# =============================
# AUTHENTICATION ENDPOINTS
# =============================

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if not all([username, email, password]):
        return jsonify({'error': 'Missing required fields'}), 400
    
    # Hash password
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Check if user exists
        cur.execute("SELECT user_id FROM users WHERE email = ? OR username = ?", 
                   (email, username))
        if cur.fetchone():
            return jsonify({'error': 'User already exists'}), 409
        
        # Create user
        cur.execute("""
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (username, email, password_hash))
        
        user_id = cur.lastrowid
        
        # Create profile
        cur.execute("""
            INSERT INTO user_profiles (user_id)
            VALUES (?)
        """, (user_id,))
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, ip_address, user_agent)
            VALUES (?, ?, ?, ?)
        """, (user_id, 'register', request.remote_addr, request.user_agent.string))
        
        conn.commit()
        
        return jsonify({
            'message': 'Registration successful',
            'user_id': user_id
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    if not all([username, password]):
        return jsonify({'error': 'Missing credentials'}), 400
    
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Verify credentials
        cur.execute("""
            SELECT user_id FROM users 
            WHERE (username = ? OR email = ?) AND password_hash = ? AND is_active = 1
        """, (username, username, password_hash))
        
        user = cur.fetchone()
        if not user:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        user_id = user['user_id']
        
        # Create session
        import secrets
        session_token = secrets.token_hex(32)
        
        cur.execute("""
            INSERT INTO sessions (user_id, token, expires_at, ip_address, user_agent)
            VALUES (?, ?, datetime('now', '+7 days'), ?, ?)
        """, (user_id, session_token, request.remote_addr, request.user_agent.string))
        
        # Update last login
        cur.execute("""
            UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE user_id = ?
        """, (user_id,))
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, ip_address, user_agent)
            VALUES (?, ?, ?, ?)
        """, (user_id, 'login', request.remote_addr, request.user_agent.string))
        
        conn.commit()
        
        # Set session
        session['user_id'] = user_id
        session['token'] = session_token
        
        return jsonify({
            'message': 'Login successful',
            'token': session_token,
            'user_id': user_id
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/logout', methods=['POST'])
@login_required
def logout():
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Invalidate session
        cur.execute("""
            UPDATE sessions SET expires_at = CURRENT_TIMESTAMP 
            WHERE user_id = ? AND token = ?
        """, (session['user_id'], session.get('token')))
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, ip_address, user_agent)
            VALUES (?, ?, ?, ?)
        """, (session['user_id'], 'logout', request.remote_addr, request.user_agent.string))
        
        conn.commit()
        
        # Clear session
        session.clear()
        
        return jsonify({'message': 'Logout successful'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# SEARCH AND ANALYTICS ENDPOINTS
# =============================

@app.route('/api/search/zipcode/<zipcode>')
def search_zipcode(zipcode):
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get location info
        cur.execute("""
            SELECT * FROM locations 
            WHERE zipcode = ? OR zipcode LIKE ?
            ORDER BY borough
        """, (zipcode, f'{zipcode}%'))
        
        locations = [dict(row) for row in cur.fetchall()]
        
        if not locations:
            return jsonify({'error': 'Zipcode not found'}), 404
        
        # Get risk scores for each location
        for loc in locations:
            cur.execute("""
                SELECT * FROM neighborhood_risk_scores 
                WHERE location_id = ? 
                ORDER BY calculation_date DESC 
                LIMIT 1
            """, (loc['location_id'],))
            
            risk_score = cur.fetchone()
            loc['risk_score'] = dict(risk_score) if risk_score else None
            
            # Get recent incidents
            cur.execute("""
                SELECT COUNT(*) as shooting_count
                FROM shootings 
                WHERE location_id = ?
                AND date_id IN (SELECT time_id FROM time_periods WHERE date >= date('now', '-90 days'))
            """, (loc['location_id'],))
            
            loc['recent_shootings'] = cur.fetchone()['shooting_count']
            
            cur.execute("""
                SELECT COUNT(*) as bite_count
                FROM dog_bites 
                WHERE location_id = ?
                AND time_id IN (SELECT time_id FROM time_periods WHERE date >= date('now', '-90 days'))
            """, (loc['location_id'],))
            
            loc['recent_dog_bites'] = cur.fetchone()['bite_count']
            
            # Get air quality
            cur.execute("""
                SELECT AVG(aq.data_value) as avg_quality, aqi.name, aqi.unit
                FROM air_quality aq
                JOIN air_quality_indicators aqi ON aq.indicator_id = aqi.indicator_id
                WHERE aq.location_id = ?
                GROUP BY aq.indicator_id
            """, (loc['location_id'],))
            
            loc['air_quality'] = [dict(row) for row in cur.fetchall()]
        
        # Log search if user is logged in
        if 'user_id' in session:
            cur.execute("""
                INSERT INTO user_activity_logs (user_id, activity_type, activity_details, ip_address, user_agent)
                VALUES (?, ?, ?, ?, ?)
            """, (session['user_id'], 'search', json.dumps({'zipcode': zipcode}), 
                  request.remote_addr, request.user_agent.string))
            conn.commit()
        
        return jsonify({
            'locations': locations,
            'search_zipcode': zipcode
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/search/borough/<borough>')
def search_borough(borough):
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get borough summary
        cur.execute("""
            SELECT * FROM borough_summaries 
            WHERE borough = ? 
            ORDER BY summary_date DESC 
            LIMIT 1
        """, (borough.upper(),))
        
        summary = cur.fetchone()
        
        if not summary:
            return jsonify({'error': 'Borough not found'}), 404
        
        # Get top 5 riskiest neighborhoods in borough
        cur.execute("""
            SELECT l.*, nrs.overall_risk_score, nrs.risk_level
            FROM locations l
            JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.borough = ?
            ORDER BY nrs.overall_risk_score DESC
            LIMIT 5
        """, (borough.upper(),))
        
        riskiest = [dict(row) for row in cur.fetchall()]
        
        # Get top 5 safest neighborhoods in borough
        cur.execute("""
            SELECT l.*, nrs.overall_risk_score, nrs.risk_level
            FROM locations l
            JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.borough = ?
            ORDER BY nrs.overall_risk_score ASC
            LIMIT 5
        """, (borough.upper(),))
        
        safest = [dict(row) for row in cur.fetchall()]
        
        # Get trend analysis
        cur.execute("""
            SELECT * FROM trend_analysis 
            WHERE location_id IN (SELECT location_id FROM locations WHERE borough = ?)
            ORDER BY calculated_at DESC
            LIMIT 10
        """, (borough.upper(),))
        
        trends = [dict(row) for row in cur.fetchall()]
        
        return jsonify({
            'borough': borough.upper(),
            'summary': dict(summary),
            'riskiest_neighborhoods': riskiest,
            'safest_neighborhoods': safest,
            'trends': trends
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/compare/neighborhoods', methods=['POST'])
@login_required
def compare_neighborhoods():
    data = request.json
    zipcodes = data.get('zipcodes', [])
    comparison_name = data.get('name', 'Comparison')
    
    if len(zipcodes) < 2:
        return jsonify({'error': 'Please provide at least 2 zipcodes'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        comparison_data = []
        
        for zipcode in zipcodes[:10]:  # Limit to 10 comparisons
            cur.execute("""
                SELECT l.*, nrs.*
                FROM locations l
                LEFT JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
                WHERE l.zipcode = ?
                ORDER BY nrs.calculation_date DESC
                LIMIT 1
            """, (zipcode,))
            
            result = cur.fetchone()
            if result:
                comparison_data.append(dict(result))
        
        # Save comparison
        cur.execute("""
            INSERT INTO neighborhood_comparisons 
            (user_id, comparison_name, zipcodes, comparison_date)
            VALUES (?, ?, ?, DATE('now'))
        """, (session['user_id'], comparison_name, json.dumps(zipcodes)))
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, activity_details, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?)
        """, (session['user_id'], 'comparison', 
              json.dumps({'comparison_name': comparison_name, 'zipcodes': zipcodes}),
              request.remote_addr, request.user_agent.string))
        
        conn.commit()
        
        return jsonify({
            'comparison_name': comparison_name,
            'data': comparison_data,
            'summary': {
                'avg_risk_score': sum(item['overall_risk_score'] or 0 for item in comparison_data) / len(comparison_data),
                'highest_risk': max(comparison_data, key=lambda x: x['overall_risk_score'] or 0),
                'lowest_risk': min(comparison_data, key=lambda x: x['overall_risk_score'] or 0)
            }
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# SAFETY REPORT ENDPOINTS
# =============================

@app.route('/api/reports', methods=['POST'])
@login_required
def submit_report():
    data = request.json
    
    required_fields = ['title', 'description', 'report_type', 'severity', 'borough', 'zipcode']
    if not all(field in data for field in required_fields):
        return jsonify({'error': 'Missing required fields'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get or create location
        cur.execute("""
            SELECT location_id FROM locations 
            WHERE borough = ? AND zipcode = ?
        """, (data['borough'].upper(), data['zipcode']))
        
        location_result = cur.fetchone()
        if location_result:
            location_id = location_result['location_id']
        else:
            cur.execute("""
                INSERT INTO locations (borough, zipcode) VALUES (?, ?)
            """, (data['borough'].upper(), data['zipcode']))
            location_id = cur.lastrowid
        
        # Insert report
        cur.execute("""
            INSERT INTO safety_reports 
            (user_id, location_id, report_type, title, description, severity, report_date, status)
            VALUES (?, ?, ?, ?, ?, ?, DATE('now'), 'pending')
        """, (session['user_id'], location_id, data['report_type'], 
              data['title'], data['description'], data['severity']))
        
        report_id = cur.lastrowid
        
        # Add to audit log
        cur.execute("""
            INSERT INTO report_audit_log 
            (report_id, changed_by_user_id, change_type, new_status)
            VALUES (?, ?, ?, ?)
        """, (report_id, session['user_id'], 'create', 'pending'))
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, activity_details, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?)
        """, (session['user_id'], 'report_submit', 
              json.dumps({'report_id': report_id, 'report_type': data['report_type']}),
              request.remote_addr, request.user_agent.string))
        
        conn.commit()
        
        return jsonify({
            'message': 'Report submitted successfully',
            'report_id': report_id,
            'status': 'pending'
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/reports')
@login_required
def get_reports():
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get user's reports
        cur.execute("""
            SELECT sr.*, l.borough, l.zipcode, l.neighborhood_name
            FROM safety_reports sr
            JOIN locations l ON sr.location_id = l.location_id
            WHERE sr.user_id = ?
            ORDER BY sr.created_at DESC
        """, (session['user_id'],))
        
        reports = [dict(row) for row in cur.fetchall()]
        
        return jsonify({'reports': reports})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/reports/nearby')
def get_nearby_reports():
    borough = request.args.get('borough')
    zipcode = request.args.get('zipcode')
    radius_miles = float(request.args.get('radius', 5))
    
    if not borough:
        return jsonify({'error': 'Borough is required'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get verified reports in the borough
        cur.execute("""
            SELECT sr.*, l.borough, l.zipcode, u.username as reporter_name
            FROM safety_reports sr
            JOIN locations l ON sr.location_id = l.location_id
            JOIN users u ON sr.user_id = u.user_id
            WHERE l.borough = ? 
            AND sr.status = 'verified'
            AND sr.report_date >= date('now', '-30 days')
            ORDER BY sr.severity DESC, sr.created_at DESC
            LIMIT 50
        """, (borough.upper(),))
        
        reports = [dict(row) for row in cur.fetchall()]
        
        return jsonify({
            'borough': borough,
            'reports': reports,
            'count': len(reports)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# ANALYTICAL DASHBOARD ENDPOINTS
# =============================

@app.route('/api/dashboard/summary')
def dashboard_summary():
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Overall statistics
        cur.execute("SELECT COUNT(*) as total_locations FROM locations")
        total_locations = cur.fetchone()['total_locations']
        
        cur.execute("SELECT COUNT(*) as total_shootings FROM shootings")
        total_shootings = cur.fetchone()['total_shootings']
        
        cur.execute("SELECT COUNT(*) as total_dog_bites FROM dog_bites")
        total_dog_bites = cur.fetchone()['total_dog_bites']
        
        cur.execute("SELECT COUNT(DISTINCT user_id) as total_users FROM users")
        total_users = cur.fetchone()['total_users']
        
        cur.execute("SELECT COUNT(*) as total_reports FROM safety_reports WHERE status = 'verified'")
        total_reports = cur.fetchone()['total_reports']
        
        # Borough rankings by risk
        cur.execute("""
            SELECT l.borough, 
                   AVG(nrs.overall_risk_score) as avg_risk_score,
                   COUNT(DISTINCT nrs.location_id) as neighborhoods_rated
            FROM locations l
            JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            GROUP BY l.borough
            ORDER BY avg_risk_score DESC
        """)
        
        borough_rankings = [dict(row) for row in cur.fetchall()]
        
        # Recent trends
        cur.execute("""
            SELECT metric_name, trend_direction, COUNT(*) as count
            FROM trend_analysis
            WHERE calculated_at >= date('now', '-7 days')
            GROUP BY metric_name, trend_direction
        """)
        
        recent_trends = [dict(row) for row in cur.fetchall()]
        
        # Most active reporters
        cur.execute("""
            SELECT u.username, COUNT(sr.report_id) as report_count
            FROM safety_reports sr
            JOIN users u ON sr.user_id = u.user_id
            WHERE sr.created_at >= date('now', '-30 days')
            GROUP BY u.user_id
            ORDER BY report_count DESC
            LIMIT 10
        """)
        
        top_reporters = [dict(row) for row in cur.fetchall()]
        
        return jsonify({
            'summary': {
                'total_locations': total_locations,
                'total_shootings': total_shootings,
                'total_dog_bites': total_dog_bites,
                'total_users': total_users,
                'total_verified_reports': total_reports
            },
            'borough_rankings': borough_rankings,
            'recent_trends': recent_trends,
            'top_reporters': top_reporters
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/dashboard/heatmap')
def risk_heatmap():
    try:
        conn = get_db()
        cur = conn.cursor()
        
        cur.execute("""
            SELECT l.location_id, l.borough, l.zipcode, 
                   l.latitude, l.longitude, l.neighborhood_name,
                   nrs.overall_risk_score, nrs.risk_level
            FROM locations l
            JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.latitude IS NOT NULL AND l.longitude IS NOT NULL
            AND nrs.calculation_date = (SELECT MAX(calculation_date) FROM neighborhood_risk_scores)
        """)
        
        heatmap_data = []
        for row in cur.fetchall():
            data = dict(row)
            # Add color based on risk level
            if data['risk_level'] == 'low':
                data['color'] = '#4CAF50'  # Green
            elif data['risk_level'] == 'medium':
                data['color'] = '#FFC107'  # Yellow
            elif data['risk_level'] == 'high':
                data['color'] = '#FF9800'  # Orange
            else:
                data['color'] = '#F44336'  # Red
            heatmap_data.append(data)
        
        return jsonify({'heatmap_data': heatmap_data})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/dashboard/trends/<metric>')
def get_trends(metric):
    try:
        conn = get_db()
        cur = conn.cursor()
        
        valid_metrics = ['shootings', 'dog_bites', 'air_quality', 'risk_score']
        if metric not in valid_metrics:
            return jsonify({'error': 'Invalid metric'}), 400
        
        if metric == 'shootings':
            cur.execute("""
                SELECT tp.year, tp.month, COUNT(*) as count
                FROM shootings s
                JOIN time_periods tp ON s.time_id = tp.time_id
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
            """)
        elif metric == 'dog_bites':
            cur.execute("""
                SELECT tp.year, tp.month, COUNT(*) as count
                FROM dog_bites db
                JOIN time_periods tp ON db.time_id = tp.time_id
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
            """)
        elif metric == 'air_quality':
            cur.execute("""
                SELECT tp.year, tp.month, AVG(aq.data_value) as avg_value
                FROM air_quality aq
                JOIN time_periods tp ON aq.time_id = tp.time_id
                WHERE aq.indicator_id = 375
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
            """)
        else:  # risk_score
            cur.execute("""
                SELECT calculation_date as date, AVG(overall_risk_score) as avg_score
                FROM neighborhood_risk_scores
                GROUP BY calculation_date
                ORDER BY calculation_date
            """)
        
        trends = [dict(row) for row in cur.fetchall()]
        
        return jsonify({
            'metric': metric,
            'trends': trends
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# USER PROFILE ENDPOINTS
# =============================

@app.route('/api/profile', methods=['GET', 'PUT'])
@login_required
def user_profile():
    try:
        conn = get_db()
        cur = conn.cursor()
        
        if request.method == 'GET':
            cur.execute("""
                SELECT u.*, up.* 
                FROM users u
                JOIN user_profiles up ON u.user_id = up.user_id
                WHERE u.user_id = ?
            """, (session['user_id'],))
            
            profile = dict(cur.fetchone())
            
            # Get user stats
            cur.execute("""
                SELECT COUNT(*) as report_count FROM safety_reports WHERE user_id = ?
            """, (session['user_id'],))
            
            profile['stats'] = dict(cur.fetchone())
            
            # Get saved searches
            cur.execute("""
                SELECT * FROM saved_searches 
                WHERE user_id = ? AND is_active = 1
                ORDER BY created_at DESC
            """, (session['user_id'],))
            
            profile['saved_searches'] = [dict(row) for row in cur.fetchall()]
            
            return jsonify({'profile': profile})
            
        else:  # PUT - Update profile
            data = request.json
            
            update_fields = []
            params = []
            
            if 'full_name' in data:
                update_fields.append("full_name = ?")
                params.append(data['full_name'])
            
            if 'home_zipcode' in data:
                update_fields.append("home_zipcode = ?")
                params.append(data['home_zipcode'])
            
            if 'preferred_borough' in data:
                update_fields.append("preferred_borough = ?")
                params.append(data['preferred_borough'])
            
            if 'risk_preference' in data:
                update_fields.append("risk_preference = ?")
                params.append(data['risk_preference'])
            
            if update_fields:
                params.append(session['user_id'])
                query = f"""
                    UPDATE user_profiles 
                    SET {', '.join(update_fields)}
                    WHERE user_id = ?
                """
                cur.execute(query, params)
                conn.commit()
            
            return jsonify({'message': 'Profile updated successfully'})
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# FEEDBACK ENDPOINT
# =============================

@app.route('/api/feedback', methods=['POST'])
@login_required
def submit_feedback():
    data = request.json
    
    if 'feedback_type' not in data or 'comments' not in data:
        return jsonify({'error': 'Missing required fields'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO user_feedback 
            (user_id, feedback_type, rating, comments)
            VALUES (?, ?, ?, ?)
        """, (session['user_id'], data['feedback_type'], 
              data.get('rating'), data['comments']))
        
        conn.commit()
        
        return jsonify({'message': 'Feedback submitted successfully'}), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# ADMIN ENDPOINTS (Optional)
# =============================

@app.route('/api/admin/reports/pending')
@login_required
def get_pending_reports():
    # In a real app, you would check if user is admin
    try:
        conn = get_db()
        cur = conn.cursor()
        
        cur.execute("""
            SELECT sr.*, l.borough, l.zipcode, u.username as reporter_name
            FROM safety_reports sr
            JOIN locations l ON sr.location_id = l.location_id
            JOIN users u ON sr.user_id = u.user_id
            WHERE sr.status = 'pending'
            ORDER BY sr.created_at DESC
        """)
        
        reports = [dict(row) for row in cur.fetchall()]
        
        return jsonify({'pending_reports': reports})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/admin/reports/<int:report_id>/verify', methods=['POST'])
@login_required
def verify_report(report_id):
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Update report status
        cur.execute("""
            UPDATE safety_reports 
            SET status = 'verified'
            WHERE report_id = ?
        """, (report_id,))
        
        # Add to audit log
        cur.execute("""
            INSERT INTO report_audit_log 
            (report_id, changed_by_user_id, change_type, old_status, new_status)
            VALUES (?, ?, ?, ?, ?)
        """, (report_id, session['user_id'], 'verify', 'pending', 'verified'))
        
        conn.commit()
        
        return jsonify({'message': 'Report verified successfully'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# =============================
# FRONTEND ROUTES
# =============================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/search')
def search_page():
    return render_template('search.html')

@app.route('/compare')
def compare_page():
    return render_template('compare.html')

@app.route('/reports')
def reports_page():
    return render_template('reports.html')

@app.route('/profile')
def profile_page():
    return render_template('profile.html')

def create_basic_templates():
    """Create basic HTML templates for the frontend"""
    
    # Create index.html
    index_html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>NYC Risk Advisor</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body { padding-top: 20px; }
            .risk-low { background-color: #d4edda; }
            .risk-medium { background-color: #fff3cd; }
            .risk-high { background-color: #f8d7da; }
            .risk-very-high { background-color: #dc3545; color: white; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>NYC Risk Advisor</h1>
            <p class="lead">Assessing safety risks across New York City neighborhoods</p>
            
            <div class="row mt-4">
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Search Location</h5>
                            <div class="input-group">
                                <input type="text" id="searchInput" class="form-control" placeholder="Enter ZIP code or borough">
                                <button class="btn btn-primary" onclick="searchLocation()">Search</button>
                            </div>
                        </div>
                    </div>
                    
                    <div class="card mt-3">
                        <div class="card-body">
                            <h5 class="card-title">Quick Stats</h5>
                            <div id="quickStats">Loading...</div>
                        </div>
                    </div>
                </div>
                
                <div class="col-md-6">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Navigation</h5>
                            <div class="list-group">
                                <a href="/dashboard" class="list-group-item list-group-item-action">Analytics Dashboard</a>
                                <a href="/search" class="list-group-item list-group-item-action">Advanced Search</a>
                                <a href="/compare" class="list-group-item list-group-item-action">Compare Neighborhoods</a>
                                <a href="/reports" class="list-group-item list-group-item-action">Safety Reports</a>
                                <a href="/profile" class="list-group-item list-group-item-action">My Profile</a>
                            </div>
                        </div>
                    </div>
                    
                    <div class="card mt-3">
                        <div class="card-body">
                            <h5 class="card-title">Recent Updates</h5>
                            <div id="recentUpdates">Loading recent updates...</div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="row mt-4">
                <div class="col-12">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">About NYC Risk Advisor</h5>
                            <p>This application combines data from multiple NYC public datasets to provide comprehensive risk assessments for neighborhoods. Our risk scores consider:</p>
                            <ul>
                                <li>Air Quality Measurements</li>
                                <li>Dog Bite Incidents</li>
                                <li>Shooting Incidents</li>
                                <li>User-Submitted Safety Reports</li>
                            </ul>
                            <p>Login to submit your own safety reports and save your searches!</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        <script>
            async function loadQuickStats() {
                try {
                    const response = await fetch('/api/dashboard/summary');
                    const data = await response.json();
                    
                    const stats = data.summary;
                    document.getElementById('quickStats').innerHTML = `
                        <p>📍 <strong>${stats.total_locations}</strong> locations monitored</p>
                        <p>🔫 <strong>${stats.total_shootings}</strong> shooting incidents</p>
                        <p>🐕 <strong>${stats.total_dog_bites}</strong> dog bite incidents</p>
                        <p>👥 <strong>${stats.total_users}</strong> registered users</p>
                    `;
                } catch (error) {
                    console.error('Error loading stats:', error);
                }
            }
            
            function searchLocation() {
                const query = document.getElementById('searchInput').value;
                if (query.trim()) {
                    if (/^\d{5}$/.test(query)) {
                        window.location.href = `/search?zipcode=${query}`;
                    } else {
                        window.location.href = `/search?borough=${encodeURIComponent(query)}`;
                    }
                }
            }
            
            // Load quick stats on page load
            loadQuickStats();
        </script>
    </body>
    </html>
    """
    
    # Create dashboard.html
    dashboard_html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Dashboard - NYC Risk Advisor</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            .card { margin-bottom: 20px; }
            .risk-badge {
                padding: 5px 10px;
                border-radius: 15px;
                font-size: 0.8em;
                font-weight: bold;
            }
            .risk-low { background-color: #d4edda; color: #155724; }
            .risk-medium { background-color: #fff3cd; color: #856404; }
            .risk-high { background-color: #f8d7da; color: #721c24; }
            .risk-very-high { background-color: #dc3545; color: white; }
        </style>
    </head>
    <body>
        <nav class="navbar navbar-expand-lg navbar-light bg-light">
            <div class="container">
                <a class="navbar-brand" href="/">NYC Risk Advisor</a>
                <div class="navbar-nav">
                    <a class="nav-link" href="/">Home</a>
                    <a class="nav-link active" href="/dashboard">Dashboard</a>
                    <a class="nav-link" href="/search">Search</a>
                    <a class="nav-link" href="/compare">Compare</a>
                    <a class="nav-link" href="/reports">Reports</a>
                </div>
            </div>
        </nav>
        
        <div class="container mt-4">
            <h1>Analytics Dashboard</h1>
            <p class="lead">Comprehensive view of NYC risk data and trends</p>
            
            <div class="row">
                <div class="col-md-8">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Risk Score Distribution</h5>
                            <canvas id="riskDistributionChart"></canvas>
                        </div>
                    </div>
                    
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Trend Analysis</h5>
                            <div class="btn-group" role="group">
                                <button type="button" class="btn btn-outline-primary" onclick="loadTrend('shootings')">Shootings</button>
                                <button type="button" class="btn btn-outline-primary" onclick="loadTrend('dog_bites')">Dog Bites</button>
                                <button type="button" class="btn btn-outline-primary" onclick="loadTrend('air_quality')">Air Quality</button>
                                <button type="button" class="btn btn-outline-primary" onclick="loadTrend('risk_score')">Risk Scores</button>
                            </div>
                            <canvas id="trendChart" class="mt-3"></canvas>
                        </div>
                    </div>
                </div>
                
                <div class="col-md-4">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Borough Rankings</h5>
                            <div id="boroughRankings">Loading...</div>
                        </div>
                    </div>
                    
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Risk Heatmap</h5>
                            <p>View interactive heatmap of risk scores across NYC:</p>
                            <a href="#heatmapModal" data-bs-toggle="modal" class="btn btn-primary">View Heatmap</a>
                        </div>
                    </div>
                    
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Top Risky Neighborhoods</h5>
                            <div id="topRisky">Loading...</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- Heatmap Modal -->
        <div class="modal fade" id="heatmapModal" tabindex="-1">
            <div class="modal-dialog modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">NYC Risk Heatmap</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <div id="heatmapContainer">
                            <p>Loading heatmap data...</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        <script>
            let trendChart = null;
            let distributionChart = null;
            
            async function loadDashboardData() {
                await loadBoroughRankings();
                await loadTopRisky();
                await loadRiskDistribution();
                await loadTrend('shootings');
            }
            
            async function loadBoroughRankings() {
                try {
                    const response = await fetch('/api/dashboard/summary');
                    const data = await response.json();
                    
                    let html = '<ol class="list-group list-group-numbered">';
                    data.borough_rankings.forEach(borough => {
                        const riskLevel = getRiskLevel(borough.avg_risk_score);
                        html += `
                            <li class="list-group-item d-flex justify-content-between align-items-start">
                                <div class="ms-2 me-auto">
                                    <div class="fw-bold">${borough.borough}</div>
                                    ${borough.neighborhoods_rated} neighborhoods
                                </div>
                                <span class="risk-badge ${riskLevel}">
                                    Score: ${borough.avg_risk_score.toFixed(1)}
                                </span>
                            </li>
                        `;
                    });
                    html += '</ol>';
                    
                    document.getElementById('boroughRankings').innerHTML = html;
                } catch (error) {
                    console.error('Error loading borough rankings:', error);
                }
            }
            
            async function loadTopRisky() {
                try {
                    const response = await fetch('/api/search/borough/BROOKLYN');
                    const data = await response.json();
                    
                    let html = '<ul class="list-group">';
                    data.riskiest_neighborhoods.forEach(neighborhood => {
                        html += `
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                ${neighborhood.neighborhood_name || 'Unknown'}
                                <span class="risk-badge ${neighborhood.risk_level}">
                                    ${neighborhood.overall_risk_score.toFixed(1)}
                                </span>
                            </li>
                        `;
                    });
                    html += '</ul>';
                    
                    document.getElementById('topRisky').innerHTML = html;
                } catch (error) {
                    console.error('Error loading top risky:', error);
                }
            }
            
            async function loadRiskDistribution() {
                try {
                    const response = await fetch('/api/dashboard/heatmap');
                    const data = await response.json();
                    
                    const scores = data.heatmap_data.map(item => item.overall_risk_score);
                    const ctx = document.getElementById('riskDistributionChart').getContext('2d');
                    
                    if (distributionChart) {
                        distributionChart.destroy();
                    }
                    
                    distributionChart = new Chart(ctx, {
                        type: 'histogram',
                        data: {
                            datasets: [{
                                label: 'Risk Score Distribution',
                                data: scores,
                                backgroundColor: 'rgba(54, 162, 235, 0.5)',
                                borderColor: 'rgba(54, 162, 235, 1)',
                                borderWidth: 1
                            }]
                        },
                        options: {
                            scales: {
                                y: {
                                    beginAtZero: true,
                                    title: {
                                        display: true,
                                        text: 'Number of Locations'
                                    }
                                },
                                x: {
                                    title: {
                                        display: true,
                                        text: 'Risk Score'
                                    }
                                }
                            }
                        }
                    });
                } catch (error) {
                    console.error('Error loading risk distribution:', error);
                }
            }
            
            async function loadTrend(metric) {
                try {
                    const response = await fetch(`/api/dashboard/trends/${metric}`);
                    const data = await response.json();
                    
                    const ctx = document.getElementById('trendChart').getContext('2d');
                    
                    if (trendChart) {
                        trendChart.destroy();
                    }
                    
                    const labels = data.trends.map(item => {
                        if (item.year && item.month) {
                            return `${item.year}-${item.month.toString().padStart(2, '0')}`;
                        } else if (item.date) {
                            return item.date;
                        }
                        return '';
                    });
                    
                    const values = data.trends.map(item => item.count || item.avg_value || item.avg_score || 0);
                    
                    trendChart = new Chart(ctx, {
                        type: 'line',
                        data: {
                            labels: labels,
                            datasets: [{
                                label: metric.replace('_', ' ').toUpperCase(),
                                data: values,
                                borderColor: 'rgb(75, 192, 192)',
                                tension: 0.1
                            }]
                        },
                        options: {
                            responsive: true,
                            scales: {
                                y: {
                                    beginAtZero: true
                                }
                            }
                        }
                    });
                } catch (error) {
                    console.error('Error loading trend:', error);
                }
            }
            
            function getRiskLevel(score) {
                if (score < 25) return 'risk-low';
                if (score < 50) return 'risk-medium';
                if (score < 75) return 'risk-high';
                return 'risk-very-high';
            }
            
            // Load dashboard data on page load
            loadDashboardData();
        </script>
    </body>
    </html>
    """
    
    # Create search.html
    search_html = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Search - NYC Risk Advisor</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            .search-result { 
                margin-bottom: 20px; 
                padding: 15px;
                border-radius: 5px;
                border: 1px solid #dee2e6;
            }
            .risk-low { border-left: 5px solid #28a745; }
            .risk-medium { border-left: 5px solid #ffc107; }
            .risk-high { border-left: 5px solid #fd7e14; }
            .risk-very-high { border-left: 5px solid #dc3545; }
        </style>
    </head>
    <body>
        <nav class="navbar navbar-expand-lg navbar-light bg-light">
            <div class="container">
                <a class="navbar-brand" href="/">NYC Risk Advisor</a>
                <div class="navbar-nav">
                    <a class="nav-link" href="/">Home</a>
                    <a class="nav-link" href="/dashboard">Dashboard</a>
                    <a class="nav-link active" href="/search">Search</a>
                    <a class="nav-link" href="/compare">Compare</a>
                    <a class="nav-link" href="/reports">Reports</a>
                </div>
            </div>
        </nav>
        
        <div class="container mt-4">
            <h1>Search NYC Locations</h1>
            
            <div class="row">
                <div class="col-md-4">
                    <div class="card">
                        <div class="card-body">
                            <h5 class="card-title">Search Options</h5>
                            
                            <div class="mb-3">
                                <label class="form-label">Search by ZIP Code</label>
                                <div class="input-group">
                                    <input type="text" id="zipcodeInput" class="form-control" placeholder="e.g., 11201">
                                    <button class="btn btn-primary" onclick="searchByZipcode()">Search</button>
                                </div>
                            </div>
                            
                            <div class="mb-3">
                                <label class="form-label">Search by Borough</label>
                                <select id="boroughSelect" class="form-select">
                                    <option value="">Select a borough</option>
                                    <option value="MANHATTAN">Manhattan</option>
                                    <option value="BROOKLYN">Brooklyn</option>
                                    <option value="QUEENS">Queens</option>
                                    <option value="BRONX">Bronx</option>
                                    <option value="STATEN ISLAND">Staten Island</option>
                                </select>
                                <button class="btn btn-primary mt-2 w-100" onclick="searchByBorough()">Search Borough</button>
                            </div>
                            
                            <div class="mb-3">
                                <label class="form-label">Risk Level Filter</label>
                                <select id="riskFilter" class="form-select" onchange="filterResults()">
                                    <option value="">All Risk Levels</option>
                                    <option value="low">Low</option>
                                    <option value="medium">Medium</option>
                                    <option value="high">High</option>
                                    <option value="very high">Very High</option>
                                </select>
                            </div>
                        </div>
                    </div>
                    
                    <div class="card mt-3">
                        <div class="card-body">
                            <h5 class="card-title">Save This Search</h5>
                            <p>Login to save your search criteria for quick access later.</p>
                            <button class="btn btn-outline-primary w-100" onclick="saveSearch()">Save Search</button>
                        </div>
                    </div>
                </div>
                
                <div class="col-md-8">
                    <div id="searchResults">
                        <div class="alert alert-info">
                            Enter search criteria to see results
                        </div>
                    </div>
                    
                    <div id="detailedView" class="d-none">
                        <button class="btn btn-secondary mb-3" onclick="backToResults()">← Back to Results</button>
                        <div id="locationDetails"></div>
                    </div>
                </div>
            </div>
        </div>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        <script>
            let currentResults = [];
            
            async function searchByZipcode() {
                const zipcode = document.getElementById('zipcodeInput').value.trim();
                if (!zipcode) {
                    alert('Please enter a ZIP code');
                    return;
                }
                
                try {
                    const response = await fetch(`/api/search/zipcode/${zipcode}`);
                    if (!response.ok) {
                        throw new Error('Location not found');
                    }
                    
                    const data = await response.json();
                    displayResults(data.locations);
                    currentResults = data.locations;
                } catch (error) {
                    document.getElementById('searchResults').innerHTML = `
                        <div class="alert alert-danger">
                            Error: ${error.message}
                        </div>
                    `;
                }
            }
            
            async function searchByBorough() {
                const borough = document.getElementById('boroughSelect').value;
                if (!borough) {
                    alert('Please select a borough');
                    return;
                }
                
                try {
                    const response = await fetch(`/api/search/borough/${borough}`);
                    if (!response.ok) {
                        throw new Error('Borough not found');
                    }
                    
                    const data = await response.json();
                    
                    // Display borough summary
                    let html = `
                        <div class="card mb-3">
                            <div class="card-body">
                                <h5 class="card-title">${data.borough} Summary</h5>
                                <p>Average Risk Score: <strong>${data.summary.avg_risk_score?.toFixed(1) || 'N/A'}</strong></p>
                                <p>Total Shootings: <strong>${data.summary.total_shootings}</strong></p>
                                <p>Total Dog Bites: <strong>${data.summary.total_dog_bites}</strong></p>
                                <p>Safest Neighborhood: <strong>${data.summary.safest_neighborhood || 'N/A'}</strong></p>
                                <p>Riskiest Neighborhood: <strong>${data.summary.riskiest_neighborhood || 'N/A'}</strong></p>
                            </div>
                        </div>
                        
                        <h5>Riskiest Neighborhoods in ${data.borough}</h5>
                    `;
                    
                    data.riskiest_neighborhoods.forEach(neighborhood => {
                        html += createResultCard(neighborhood);
                    });
                    
                    document.getElementById('searchResults').innerHTML = html;
                    currentResults = data.riskiest_neighborhoods;
                } catch (error) {
                    document.getElementById('searchResults').innerHTML = `
                        <div class="alert alert-danger">
                            Error: ${error.message}
                        </div>
                    `;
                }
            }
            
            function displayResults(locations) {
                if (!locations || locations.length === 0) {
                    document.getElementById('searchResults').innerHTML = `
                        <div class="alert alert-warning">
                            No locations found
                        </div>
                    `;
                    return;
                }
                
                let html = `<h5>Found ${locations.length} location(s)</h5>`;
                locations.forEach(location => {
                    html += createResultCard(location);
                });
                
                document.getElementById('searchResults').innerHTML = html;
            }
            
            function createResultCard(location) {
                const riskScore = location.risk_score?.overall_risk_score || 0;
                const riskLevel = location.risk_score?.risk_level || 'unknown';
                const riskClass = riskLevel.toLowerCase().replace(' ', '-');
                
                return `
                    <div class="search-result ${riskClass}" onclick="viewLocationDetails(${location.location_id})" style="cursor: pointer;">
                        <div class="d-flex justify-content-between">
                            <div>
                                <h6>${location.neighborhood_name || 'Unknown Neighborhood'}</h6>
                                <p class="mb-1">
                                    <strong>Borough:</strong> ${location.borough}<br>
                                    <strong>ZIP Code:</strong> ${location.zipcode || 'Unknown'}
                                </p>
                            </div>
                            <div class="text-end">
                                <span class="badge bg-${getRiskBadgeColor(riskLevel)}">
                                    ${riskLevel.toUpperCase()}
                                </span>
                                <h4 class="mt-2">${riskScore.toFixed(1)}</h4>
                                <small>Risk Score</small>
                            </div>
                        </div>
                        <div class="mt-2">
                            <small>
                                Recent: ${location.recent_shootings || 0} shootings, 
                                ${location.recent_dog_bites || 0} dog bites
                            </small>
                        </div>
                    </div>
                `;
            }
            
            async function viewLocationDetails(locationId) {
                try {
                    // In a real implementation, you would fetch detailed data
                    const response = await fetch(`/api/search/borough/MANHATTAN`);
                    const data = await response.json();
                    
                    // Show detailed view
                    document.getElementById('searchResults').classList.add('d-none');
                    document.getElementById('detailedView').classList.remove('d-none');
                    
                    document.getElementById('locationDetails').innerHTML = `
                        <div class="card">
                            <div class="card-body">
                                <h5 class="card-title">Location Details</h5>
                                <p>Detailed view for location ID: ${locationId}</p>
                                <p>This would show comprehensive data including:</p>
                                <ul>
                                    <li>Historical risk scores</li>
                                    <li>Incident breakdowns</li>
                                    <li>Air quality trends</li>
                                    <li>User-submitted reports</li>
                                </ul>
                                <button class="btn btn-primary" onclick="submitReportForLocation(${locationId})">
                                    Submit Safety Report
                                </button>
                            </div>
                        </div>
                    `;
                } catch (error) {
                    console.error('Error loading details:', error);
                }
            }
            
            function backToResults() {
                document.getElementById('detailedView').classList.add('d-none');
                document.getElementById('searchResults').classList.remove('d-none');
            }
            
            function filterResults() {
                const filter = document.getElementById('riskFilter').value;
                if (!filter) {
                    displayResults(currentResults);
                    return;
                }
                
                const filtered = currentResults.filter(location => {
                    const riskLevel = location.risk_score?.risk_level || 'unknown';
                    return riskLevel.toLowerCase() === filter.toLowerCase();
                });
                
                displayResults(filtered);
            }
            
            function getRiskBadgeColor(riskLevel) {
                switch(riskLevel.toLowerCase()) {
                    case 'low': return 'success';
                    case 'medium': return 'warning';
                    case 'high': return 'danger';
                    case 'very high': return 'dark';
                    default: return 'secondary';
                }
            }
            
            function saveSearch() {
                alert('Login required to save searches. This feature is available to registered users.');
            }
            
            function submitReportForLocation(locationId) {
                alert(`Submit report form for location ${locationId}`);
                // In a real implementation, this would open a report submission form
            }
            
            // Check URL for initial search
            const urlParams = new URLSearchParams(window.location.search);
            const zipcode = urlParams.get('zipcode');
            const borough = urlParams.get('borough');
            
            if (zipcode) {
                document.getElementById('zipcodeInput').value = zipcode;
                setTimeout(() => searchByZipcode(), 100);
            } else if (borough) {
                document.getElementById('boroughSelect').value = borough.toUpperCase();
                setTimeout(() => searchByBorough(), 100);
            }
        </script>
    </body>
    </html>
    """
    
    # Save all templates
    templates = {
        'index.html': index_html,
        'dashboard.html': dashboard_html,
        'search.html': search_html
    }
    
    for filename, content in templates.items():
        with open(f'templates/{filename}', 'w') as f:
            f.write(content)
    
    print("Basic HTML templates created successfully!")

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    # Create basic HTML templates
    create_basic_templates()
    
    app.run(debug=True, port=5000)