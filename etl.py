import pandas as pd
import sqlite3
import json
from datetime import datetime
import hashlib
import re

def create_tables():
    """Create all necessary tables"""
    conn = sqlite3.connect("nyc_risk.db")
    cur = conn.cursor()
    
    # Define all table creation SQL directly
    tables_sql = [
        # 1. users - for authentication
        """CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            CONSTRAINT email_format CHECK (email LIKE '%_@__%.__%')
        );""",
        
        # 2. user_profiles
        """CREATE TABLE IF NOT EXISTS user_profiles (
            profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            full_name TEXT,
            home_zipcode TEXT,
            preferred_borough TEXT,
            risk_preference TEXT CHECK (risk_preference IN ('low', 'medium', 'high')),
            notification_preferences TEXT DEFAULT 'all',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );""",
        
        # 3. sessions
        """CREATE TABLE IF NOT EXISTS sessions (
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL,
            ip_address TEXT,
            user_agent TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );""",
        
        # 4. locations
        """CREATE TABLE IF NOT EXISTS locations (
            location_id INTEGER PRIMARY KEY AUTOINCREMENT,
            borough TEXT NOT NULL,
            zipcode TEXT NOT NULL,
            neighborhood_name TEXT,
            latitude REAL,
            longitude REAL,
            population INTEGER,
            area_sq_miles REAL,
            UNIQUE(borough, zipcode)
        );""",
        
        # 5. time_periods
        """CREATE TABLE IF NOT EXISTS time_periods (
            time_id INTEGER PRIMARY KEY AUTOINCREMENT,
            date DATE UNIQUE NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            day INTEGER NOT NULL,
            day_of_week TEXT,
            is_weekend BOOLEAN,
            season TEXT,
            CHECK (year BETWEEN 2000 AND 2030),
            CHECK (month BETWEEN 1 AND 12),
            CHECK (day BETWEEN 1 AND 31)
        );""",
        
        # 6. air_quality_indicators
        """CREATE TABLE IF NOT EXISTS air_quality_indicators (
            indicator_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            unit TEXT NOT NULL,
            safe_level_max REAL,
            hazardous_level_min REAL,
            description TEXT
        );""",
        
        # 7. air_quality
        """CREATE TABLE IF NOT EXISTS air_quality (
            aq_id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicator_id INTEGER NOT NULL,
            geo_join_id TEXT NOT NULL,
            place_name TEXT NOT NULL,
            time_id INTEGER NOT NULL,
            data_value REAL NOT NULL,
            location_id INTEGER,
            FOREIGN KEY (indicator_id) REFERENCES air_quality_indicators(indicator_id),
            FOREIGN KEY (time_id) REFERENCES time_periods(time_id),
            FOREIGN KEY (location_id) REFERENCES locations(location_id),
            UNIQUE(indicator_id, geo_join_id, time_id)
        );""",
        
        # 8. species
        """CREATE TABLE IF NOT EXISTS species (
            species_id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_name TEXT UNIQUE NOT NULL
        );""",
        
        # 9. breeds
        """CREATE TABLE IF NOT EXISTS breeds (
            breed_id INTEGER PRIMARY KEY AUTOINCREMENT,
            breed_name TEXT UNIQUE NOT NULL,
            breed_category TEXT,
            avg_weight_lbs REAL
        );""",
        
        # 10. dog_bites
        """CREATE TABLE IF NOT EXISTS dog_bites (
            bite_id INTEGER PRIMARY KEY AUTOINCREMENT,
            time_id INTEGER NOT NULL,
            species_id INTEGER NOT NULL,
            breed_id INTEGER NOT NULL,
            age TEXT,
            gender TEXT CHECK (gender IN ('M', 'F', 'U')),
            spay_neuter BOOLEAN,
            location_id INTEGER NOT NULL,
            FOREIGN KEY (time_id) REFERENCES time_periods(time_id),
            FOREIGN KEY (species_id) REFERENCES species(species_id),
            FOREIGN KEY (breed_id) REFERENCES breeds(breed_id),
            FOREIGN KEY (location_id) REFERENCES locations(location_id)
        );""",
        
        # 11. perpetrators
        """CREATE TABLE IF NOT EXISTS perpetrators (
            perp_id INTEGER PRIMARY KEY AUTOINCREMENT,
            age_group TEXT CHECK (age_group IN ('<18', '18-24', '25-44', '45-64', '65+', 'UNKNOWN')),
            sex TEXT CHECK (sex IN ('M', 'F', 'U')),
            race TEXT
        );""",
        
        # 12. victims
        """CREATE TABLE IF NOT EXISTS victims (
            vic_id INTEGER PRIMARY KEY AUTOINCREMENT,
            age_group TEXT CHECK (age_group IN ('<18', '18-24', '25-44', '45-64', '65+', 'UNKNOWN')),
            sex TEXT CHECK (sex IN ('M', 'F', 'U')),
            race TEXT
        );""",
        
        # 13. incident_locations
        """CREATE TABLE IF NOT EXISTS incident_locations (
            location_desc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_type TEXT NOT NULL,
            description TEXT
        );""",
        
        # 14. shootings - REMOVED UNIQUE constraint from incident_key
        """CREATE TABLE IF NOT EXISTS shootings (
            shooting_id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_key TEXT,
            occur_time TEXT,
            location_desc_id INTEGER,
            precinct INTEGER,
            jurisdiction_code INTEGER,
            statistical_murder_flag BOOLEAN,
            perp_id INTEGER,
            vic_id INTEGER,
            location_id INTEGER,
            time_id INTEGER,
            x_coord REAL,
            y_coord REAL,
            latitude REAL,
            longitude REAL,
            FOREIGN KEY (location_desc_id) REFERENCES incident_locations(location_desc_id),
            FOREIGN KEY (perp_id) REFERENCES perpetrators(perp_id),
            FOREIGN KEY (vic_id) REFERENCES victims(vic_id),
            FOREIGN KEY (location_id) REFERENCES locations(location_id),
            FOREIGN KEY (time_id) REFERENCES time_periods(time_id)
        );""",
        
        # 15. weather_conditions
        """CREATE TABLE IF NOT EXISTS weather_conditions (
            weather_id INTEGER PRIMARY KEY AUTOINCREMENT,
            date DATE NOT NULL,
            borough TEXT NOT NULL,
            avg_temperature_f REAL,
            precipitation_inches REAL,
            snow_depth_inches REAL,
            wind_speed_mph REAL,
            conditions TEXT,
            UNIQUE(date, borough)
        );""",
        
        # 16. safety_reports
        """CREATE TABLE IF NOT EXISTS safety_reports (
            report_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            location_id INTEGER NOT NULL,
            report_type TEXT CHECK (report_type IN ('incident', 'hazard', 'general', 'positive')),
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            severity INTEGER CHECK (severity BETWEEN 1 AND 5),
            report_date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'rejected', 'resolved')),
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (location_id) REFERENCES locations(location_id)
        );""",
        
        # 17. report_media
        """CREATE TABLE IF NOT EXISTS report_media (
            media_id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            media_type TEXT CHECK (media_type IN ('photo', 'video', 'document')),
            media_url TEXT NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (report_id) REFERENCES safety_reports(report_id) ON DELETE CASCADE
        );""",
        
        # 18. saved_searches
        """CREATE TABLE IF NOT EXISTS saved_searches (
            search_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            search_name TEXT NOT NULL,
            zipcode TEXT,
            borough TEXT,
            risk_score_min REAL,
            risk_score_max REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );""",
        
        # 19. neighborhood_comparisons
        """CREATE TABLE IF NOT EXISTS neighborhood_comparisons (
            comparison_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            comparison_name TEXT NOT NULL,
            zipcodes TEXT NOT NULL,
            comparison_date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );""",
        
        # 20. neighborhood_risk_scores - FIXED: score_percentile can be 0
        """CREATE TABLE IF NOT EXISTS neighborhood_risk_scores (
            score_id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL,
            calculation_date DATE NOT NULL,
            air_quality_score REAL DEFAULT 0,
            dog_bite_score REAL DEFAULT 0,
            shooting_score REAL DEFAULT 0,
            overall_risk_score REAL DEFAULT 0,
            risk_level TEXT CHECK (risk_level IN ('low', 'medium', 'high', 'very high')),
            score_percentile INTEGER CHECK (score_percentile BETWEEN 0 AND 100),
            FOREIGN KEY (location_id) REFERENCES locations(location_id),
            UNIQUE(location_id, calculation_date)
        );""",
        
        # 21. user_activity_logs
        """CREATE TABLE IF NOT EXISTS user_activity_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            activity_type TEXT NOT NULL CHECK (activity_type IN ('login', 'logout', 'search', 'report_submit', 'comparison', 'view_details')),
            activity_details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
        );""",
        
        # 22. report_audit_log
        """CREATE TABLE IF NOT EXISTS report_audit_log (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_id INTEGER NOT NULL,
            changed_by_user_id INTEGER,
            change_type TEXT NOT NULL CHECK (change_type IN ('create', 'update', 'verify', 'reject', 'resolve')),
            old_status TEXT,
            new_status TEXT,
            change_reason TEXT,
            changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (report_id) REFERENCES safety_reports(report_id) ON DELETE CASCADE,
            FOREIGN KEY (changed_by_user_id) REFERENCES users(user_id)
        );""",
        
        # 23. trend_analysis
        """CREATE TABLE IF NOT EXISTS trend_analysis (
            trend_id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER NOT NULL,
            metric_name TEXT NOT NULL,
            time_period TEXT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            value REAL NOT NULL,
            trend_direction TEXT CHECK (trend_direction IN ('increasing', 'decreasing', 'stable')),
            confidence_level REAL,
            calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (location_id) REFERENCES locations(location_id)
        );""",
        
        # 24. borough_summaries
        """CREATE TABLE IF NOT EXISTS borough_summaries (
            summary_id INTEGER PRIMARY KEY AUTOINCREMENT,
            borough TEXT NOT NULL,
            summary_date DATE NOT NULL,
            total_shootings INTEGER DEFAULT 0,
            total_dog_bites INTEGER DEFAULT 0,
            avg_air_quality REAL,
            population_density REAL,
            avg_risk_score REAL,
            safest_neighborhood TEXT,
            riskiest_neighborhood TEXT,
            calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(borough, summary_date)
        );""",
        
        # 25. zipcode_mapping
        """CREATE TABLE IF NOT EXISTS zipcode_mapping (
            mapping_id INTEGER PRIMARY KEY AUTOINCREMENT,
            zipcode TEXT NOT NULL UNIQUE,
            police_precinct INTEGER,
            community_board INTEGER,
            council_district INTEGER,
            school_district INTEGER,
            health_center_district INTEGER,
            nta_code TEXT,
            nta_name TEXT
        );""",
        
        # 26. risk_categories
        """CREATE TABLE IF NOT EXISTS risk_categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_name TEXT UNIQUE NOT NULL,
            description TEXT,
            weight REAL DEFAULT 1.0,
            is_active BOOLEAN DEFAULT 1
        );""",
        
        # 27. user_feedback
        """CREATE TABLE IF NOT EXISTS user_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            feedback_type TEXT CHECK (feedback_type IN ('bug', 'suggestion', 'data_issue', 'general')),
            rating INTEGER CHECK (rating BETWEEN 1 AND 5),
            comments TEXT NOT NULL,
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'new' CHECK (status IN ('new', 'reviewed', 'addressed', 'closed')),
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );"""
    ]
    
    # Execute each SQL statement
    for sql in tables_sql:
        try:
            cur.execute(sql)
        except sqlite3.Error as e:
            print(f"Error creating table: {e}")
    
    conn.commit()
    conn.close()
    print(f"Created {len(tables_sql)} tables successfully!")

def parse_date(date_str):
    """Parse various date formats from datasets"""
    if pd.isna(date_str):
        return None
    
    date_str = str(date_str).strip()
    
    # Try different date formats
    formats = [
        '%m/%d/%Y',  # 08/09/2021
        '%B %d %Y',  # January 01 2018
        '%Y-%m-%d',  # 2018-01-01
        '%Y/%m/%d',  # 2018/01/01
        '%m/%d/%y',  # 12/31/15
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    # If none work, try to extract year from string
    try:
        # Look for 4-digit year
        year_match = re.search(r'\b(19|20)\d{2}\b', date_str)
        if year_match:
            year = int(year_match.group())
            return datetime(year, 1, 1)
    except:
        pass
    
    return None

def load_reference_data(conn):
    """Load reference/master data"""
    cur = conn.cursor()
    
    # Load species
    species_data = [
        ('DOG',),
        ('CAT',),
        ('OTHER',)
    ]
    cur.executemany("INSERT OR IGNORE INTO species (species_name) VALUES (?)", species_data)
    
    # Load common breeds
    breeds_data = [
        ('Pit Bull', 'large', 65),
        ('Mixed/Other', 'medium', 40),
        ('UNKNOWN', 'medium', 40),
        ('American Pit Bull Mix', 'large', 60),
        ('BASENJI', 'small', 22),
        ('German Shepherd', 'large', 75),
        ('Labrador Retriever', 'large', 70),
        ('Golden Retriever', 'large', 65),
        ('Chihuahua', 'small', 6),
        ('Bulldog', 'medium', 50)
    ]
    cur.executemany("INSERT OR IGNORE INTO breeds (breed_name, breed_category, avg_weight_lbs) VALUES (?, ?, ?)", breeds_data)
    
    # Load incident locations
    locations = [
        ('STREET', 'Street/Public Way'),
        ('RESIDENCE', 'Residence/Home'),
        ('PARK', 'Park/Recreation Area'),
        ('COMMERCIAL', 'Commercial Business'),
        ('SCHOOL', 'School/Educational Facility'),
        ('PUBLIC_HOUSING', 'Public Housing'),
        ('TRANSPORTATION', 'Transportation Facility'),
        ('OTHER', 'Other/Unknown')
    ]
    cur.executemany("INSERT OR IGNORE INTO incident_locations (location_type, description) VALUES (?, ?)", locations)
    
    # Load air quality indicators
    indicators = [
        (375, 'Nitrogen dioxide (NO2)', 'ppb', 53, 100, 'Gas produced by burning fuel, can irritate airways'),
        (376, 'Fine particles (PM2.5)', 'μg/m³', 12, 35, 'Tiny particles that can get deep into lungs'),
        (377, 'Black carbon', 'μg/m³', 0.5, 2.0, 'Soot from incomplete combustion')
    ]
    cur.executemany("INSERT OR IGNORE INTO air_quality_indicators VALUES (?, ?, ?, ?, ?, ?)", indicators)
    
    # Load risk categories
    risk_categories = [
        ('Air Quality', 'Pollution levels and air quality indicators', 0.3),
        ('Public Safety', 'Crime and public safety incidents', 0.4),
        ('Animal Safety', 'Dog bites and animal-related incidents', 0.3),
        ('Environmental', 'Environmental hazards and conditions', 0.2),
        ('Infrastructure', 'Infrastructure and maintenance issues', 0.1)
    ]
    cur.executemany("INSERT OR IGNORE INTO risk_categories (category_name, description, weight) VALUES (?, ?, ?)", risk_categories)
    
    conn.commit()
    print("Reference data loaded successfully!")

def extract_locations_from_data(conn, air_df, dogs_df, shootings_df):
    """Extract unique locations from all datasets"""
    cur = conn.cursor()
    
    locations_set = set()
    
    # From air quality data
    for _, row in air_df.iterrows():
        place_name = row['Geo Place Name']
        if pd.notna(place_name):
            # Extract borough from place name
            borough = None
            place_lower = str(place_name).upper()
            if 'MANHATTAN' in place_lower:
                borough = 'MANHATTAN'
            elif 'BROOKLYN' in place_lower:
                borough = 'BROOKLYN'
            elif 'QUEENS' in place_lower:
                borough = 'QUEENS'
            elif 'BRONX' in place_lower:
                borough = 'BRONX'
            elif 'STATEN ISLAND' in place_lower or 'STATEN_ISLAND' in place_lower:
                borough = 'STATEN ISLAND'
            elif 'NYC' in place_lower or 'NEW YORK CITY' in place_lower:
                borough = 'NYC'
            
            if borough:
                locations_set.add((borough, 'Unknown', place_name, None, None))
    
    # From dog bites data
    for _, row in dogs_df.iterrows():
        borough = row['Borough']
        zipcode = row['ZipCode']
        if pd.notna(borough):
            borough_clean = str(borough).strip().upper()
            zipcode_clean = ''
            if pd.notna(zipcode):
                zipcode_clean = str(zipcode).strip()
                # Clean zipcode - take first 5 digits if longer
                if zipcode_clean and zipcode_clean != '':
                    if len(zipcode_clean) > 5:
                        zipcode_clean = zipcode_clean[:5]
                    # Ensure it's numeric
                    if not zipcode_clean.isdigit():
                        zipcode_clean = 'Unknown'
            else:
                zipcode_clean = 'Unknown'
            locations_set.add((borough_clean, zipcode_clean, None, None, None))
    
    # From shootings data
    for _, row in shootings_df.iterrows():
        borough = row['BORO']
        if pd.notna(borough):
            borough_clean = str(borough).strip().upper()
            locations_set.add((borough_clean, 'Unknown', None, None, None))
    
    # Insert locations
    count = 0
    for borough, zipcode, neighborhood, lat, lon in locations_set:
        try:
            cur.execute("""
                INSERT OR IGNORE INTO locations (borough, zipcode, neighborhood_name, latitude, longitude)
                VALUES (?, ?, ?, ?, ?)
            """, (borough, zipcode, neighborhood, lat, lon))
            count += 1
        except Exception as e:
            print(f"Error inserting location {borough}, {zipcode}: {e}")
    
    conn.commit()
    print(f"Extracted {count} unique locations")

def load_time_periods(conn, air_df, dogs_df, shootings_df):
    """Load time periods from all datasets"""
    cur = conn.cursor()
    
    dates_set = set()
    
    # Process all date columns
    def add_dates(date_series):
        for date_str in date_series:
            if pd.isna(date_str):
                continue
            date_obj = parse_date(date_str)
            if date_obj:
                dates_set.add(date_obj.date())
    
    # Air quality dates
    if 'Start_Date' in air_df.columns:
        add_dates(air_df['Start_Date'])
    
    # Dog bite dates
    if 'DateOfBite' in dogs_df.columns:
        add_dates(dogs_df['DateOfBite'])
    
    # Shooting dates
    if 'OCCUR_DATE' in shootings_df.columns:
        add_dates(shootings_df['OCCUR_DATE'])
    
    # Insert time periods
    count = 0
    for date_obj in dates_set:
        try:
            year = date_obj.year
            month = date_obj.month
            day = date_obj.day
            day_of_week = date_obj.strftime('%A')
            is_weekend = 1 if day_of_week in ['Saturday', 'Sunday'] else 0
            
            # Determine season
            if month in [12, 1, 2]:
                season = 'Winter'
            elif month in [3, 4, 5]:
                season = 'Spring'
            elif month in [6, 7, 8]:
                season = 'Summer'
            else:
                season = 'Fall'
            
            cur.execute("""
                INSERT OR IGNORE INTO time_periods 
                (date, year, month, day, day_of_week, is_weekend, season)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (date_obj, year, month, day, day_of_week, is_weekend, season))
            count += 1
        except Exception as e:
            print(f"Error inserting date {date_obj}: {e}")
    
    conn.commit()
    print(f"Loaded {count} time periods")

def load_air_quality(conn, air_df):
    """Load air quality data"""
    cur = conn.cursor()
    
    # First, create a default NYC location if it doesn't exist
    cur.execute("""
        INSERT OR IGNORE INTO locations (borough, zipcode, neighborhood_name) 
        VALUES ('NYC', '00000', 'New York City')
    """)
    
    # Get the NYC location_id
    cur.execute("SELECT location_id FROM locations WHERE borough = 'NYC' LIMIT 1")
    nyc_location = cur.fetchone()
    nyc_location_id = nyc_location[0] if nyc_location else None
    
    count = 0
    for index, row in air_df.iterrows():
        try:
            # Get time_id
            date_obj = parse_date(row['Start_Date'])
            time_id = None
            if date_obj:
                cur.execute("SELECT time_id FROM time_periods WHERE date = ?", (date_obj.date(),))
                time_result = cur.fetchone()
                time_id = time_result[0] if time_result else None
            
            # Try to find location by neighborhood name in the place_name
            place_name = row['Geo Place Name']
            location_id = nyc_location_id  # Default to NYC
            
            if pd.notna(place_name):
                place_name_str = str(place_name)
                # Extract possible borough from place name
                possible_borough = None
                place_upper = place_name_str.upper()
                
                if 'MANHATTAN' in place_upper:
                    possible_borough = 'MANHATTAN'
                elif 'BROOKLYN' in place_upper:
                    possible_borough = 'BROOKLYN'
                elif 'QUEENS' in place_upper:
                    possible_borough = 'QUEENS'
                elif 'BRONX' in place_upper:
                    possible_borough = 'BRONX'
                elif 'STATEN ISLAND' in place_upper or 'STATEN_ISLAND' in place_upper:
                    possible_borough = 'STATEN ISLAND'
                
                if possible_borough:
                    # Try to find a location with this borough
                    cur.execute("""
                        SELECT location_id FROM locations 
                        WHERE borough = ? LIMIT 1
                    """, (possible_borough,))
                    loc_result = cur.fetchone()
                    if loc_result:
                        location_id = loc_result[0]
            
            # Get data value
            data_value = 0.0
            if pd.notna(row['Data Value']):
                try:
                    data_value = float(row['Data Value'])
                except:
                    data_value = 0.0
            
            # Get indicator ID
            indicator_id = 375  # Default to NO2
            if pd.notna(row['Indicator ID']):
                try:
                    indicator_id = int(row['Indicator ID'])
                except:
                    indicator_id = 375
            
            # Get geo join ID
            geo_join_id = 'UNKNOWN'
            if pd.notna(row['Geo Join ID']):
                geo_join_id = str(row['Geo Join ID'])
            
            # Insert air quality record
            cur.execute("""
                INSERT OR REPLACE INTO air_quality 
                (indicator_id, geo_join_id, place_name, time_id, data_value, location_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                indicator_id,
                geo_join_id,
                place_name_str if pd.notna(place_name) else 'Unknown',
                time_id,
                data_value,
                location_id
            ))
            count += 1
            
            if count % 1000 == 0:
                print(f"Processed {count} air quality records...")
                
        except Exception as e:
            if count % 100 == 0:  # Print fewer errors
                print(f"Error on row {index}: {e}")
            continue
    
    conn.commit()
    print(f"Air quality data loaded successfully! {count} records")

def load_dog_bites(conn, dogs_df):
    """Load dog bite data"""
    cur = conn.cursor()
    
    count = 0
    for index, row in dogs_df.iterrows():
        try:
            # Get time_id
            date_obj = parse_date(row['DateOfBite'])
            time_id = None
            if date_obj:
                cur.execute("SELECT time_id FROM time_periods WHERE date = ?", (date_obj.date(),))
                time_result = cur.fetchone()
                time_id = time_result[0] if time_result else None
            
            # Get species_id
            species = 'DOG'
            if pd.notna(row['Species']):
                species = str(row['Species']).strip().upper()
            cur.execute("INSERT OR IGNORE INTO species (species_name) VALUES (?)", (species,))
            cur.execute("SELECT species_id FROM species WHERE species_name = ?", (species,))
            species_result = cur.fetchone()
            species_id = species_result[0] if species_result else 1
            
            # Get breed_id
            breed = 'UNKNOWN'
            if pd.notna(row['Breed']):
                breed = str(row['Breed']).strip()
            cur.execute("INSERT OR IGNORE INTO breeds (breed_name) VALUES (?)", (breed,))
            cur.execute("SELECT breed_id FROM breeds WHERE breed_name = ?", (breed,))
            breed_result = cur.fetchone()
            breed_id = breed_result[0] if breed_result else 1
            
            # Get location_id
            borough = 'UNKNOWN'
            if pd.notna(row['Borough']):
                borough = str(row['Borough']).strip().upper()
            
            zipcode = 'Unknown'
            if pd.notna(row['ZipCode']):
                zipcode_raw = str(row['ZipCode']).strip()
                if zipcode_raw and zipcode_raw != '':
                    # Clean zipcode - keep only digits
                    zipcode_digits = ''.join(filter(str.isdigit, zipcode_raw))
                    if zipcode_digits:
                        if len(zipcode_digits) > 5:
                            zipcode = zipcode_digits[:5]
                        else:
                            zipcode = zipcode_digits.zfill(5)  # Pad with leading zeros if needed
                    else:
                        zipcode = 'Unknown'
            
            # Find or create location
            cur.execute("""
                SELECT location_id FROM locations 
                WHERE borough = ? AND zipcode = ?
            """, (borough, zipcode))
            
            loc_result = cur.fetchone()
            if loc_result:
                location_id = loc_result[0]
            else:
                # Try to find by borough only
                cur.execute("""
                    SELECT location_id FROM locations 
                    WHERE borough = ? LIMIT 1
                """, (borough,))
                loc_result = cur.fetchone()
                if loc_result:
                    location_id = loc_result[0]
                else:
                    # Create new location
                    cur.execute("""
                        INSERT INTO locations (borough, zipcode) VALUES (?, ?)
                    """, (borough, zipcode))
                    location_id = cur.lastrowid
            
            # Parse age
            age = None
            if pd.notna(row['Age']):
                age = str(row['Age']).strip()
            
            # Parse gender
            gender = 'U'
            if pd.notna(row['Gender']):
                gender_raw = str(row['Gender']).strip().upper()
                if gender_raw in ['M', 'F']:
                    gender = gender_raw
            
            # Parse spay/neuter
            spay_neuter = 0
            if pd.notna(row['SpayNeuter']):
                spay_str = str(row['SpayNeuter']).lower()
                if spay_str in ['true', 'yes', '1']:
                    spay_neuter = 1
            
            # Insert dog bite record
            cur.execute("""
                INSERT INTO dog_bites 
                (time_id, species_id, breed_id, age, gender, spay_neuter, location_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (time_id, species_id, breed_id, age, gender, spay_neuter, location_id))
            
            count += 1
            
            if count % 1000 == 0:
                print(f"Processed {count} dog bite records...")
                
        except Exception as e:
            if count % 1000 == 0:
                print(f"Error on row {index}: {e}")
            continue
    
    conn.commit()
    print(f"Dog bite data loaded successfully! {count} records")

def load_shootings(conn, shootings_df):
    """Load shooting incident data"""
    cur = conn.cursor()
    
    # First, ensure we have location entries for all boroughs
    boroughs = ['MANHATTAN', 'BROOKLYN', 'QUEENS', 'BRONX', 'STATEN ISLAND']
    for borough in boroughs:
        cur.execute("""
            INSERT OR IGNORE INTO locations (borough, zipcode) 
            VALUES (?, 'Unknown')
        """, (borough,))
    
    # Track incident keys we've already seen to handle duplicates
    seen_incident_keys = set()
    
    count = 0
    duplicate_count = 0
    for index, row in shootings_df.iterrows():
        try:
            # Check for duplicate incident_key
            incident_key = None
            if pd.notna(row['INCIDENT_KEY']):
                incident_key = str(row['INCIDENT_KEY'])
                if incident_key in seen_incident_keys:
                    # Skip duplicate - or you could append a suffix
                    duplicate_count += 1
                    if duplicate_count % 100 == 0:
                        print(f"Skipped {duplicate_count} duplicate incident keys...")
                    continue
                seen_incident_keys.add(incident_key)
            
            # Get time_id
            date_obj = parse_date(row['OCCUR_DATE'])
            time_id = None
            if date_obj:
                cur.execute("SELECT time_id FROM time_periods WHERE date = ?", (date_obj.date(),))
                time_result = cur.fetchone()
                time_id = time_result[0] if time_result else None
            
            # Insert perpetrator if data exists
            perp_id = None
            perp_age = row['PERP_AGE_GROUP']
            perp_sex = row['PERP_SEX']
            perp_race = row['PERP_RACE']
            
            if pd.notna(perp_age) and str(perp_age).strip().upper() not in ['(NULL)', 'UNKNOWN', '']:
                cur.execute("""
                    INSERT INTO perpetrators (age_group, sex, race)
                    VALUES (?, ?, ?)
                """, (
                    str(perp_age).strip(),
                    str(perp_sex).strip() if pd.notna(perp_sex) else 'U',
                    str(perp_race).strip() if pd.notna(perp_race) else 'UNKNOWN'
                ))
                perp_id = cur.lastrowid
            
            # Insert victim
            vic_id = None
            vic_age = row['VIC_AGE_GROUP']
            vic_sex = row['VIC_SEX']
            vic_race = row['VIC_RACE']
            
            if pd.notna(vic_age):
                cur.execute("""
                    INSERT INTO victims (age_group, sex, race)
                    VALUES (?, ?, ?)
                """, (
                    str(vic_age).strip(),
                    str(vic_sex).strip() if pd.notna(vic_sex) else 'U',
                    str(vic_race).strip() if pd.notna(vic_race) else 'UNKNOWN'
                ))
                vic_id = cur.lastrowid
            
            # Get location_desc_id
            location_desc = 'OTHER'
            if pd.notna(row['LOCATION_DESC']):
                loc_desc = str(row['LOCATION_DESC']).strip().upper()
                if 'STREET' in loc_desc:
                    location_desc = 'STREET'
                elif 'HOUS' in loc_desc or 'RESID' in loc_desc:
                    location_desc = 'RESIDENCE'
                elif 'PARK' in loc_desc:
                    location_desc = 'PARK'
                elif 'SCHOOL' in loc_desc:
                    location_desc = 'SCHOOL'
            
            cur.execute("SELECT location_desc_id FROM incident_locations WHERE location_type = ?", 
                       (location_desc,))
            loc_desc_result = cur.fetchone()
            location_desc_id = loc_desc_result[0] if loc_desc_result else 8  # OTHER
            
            # Get location_id
            borough = 'UNKNOWN'
            if pd.notna(row['BORO']):
                borough = str(row['BORO']).strip().upper()
            
            cur.execute("""
                SELECT location_id FROM locations WHERE borough = ? LIMIT 1
            """, (borough,))
            
            loc_result = cur.fetchone()
            if loc_result:
                location_id = loc_result[0]
            else:
                # Create new location for this borough
                cur.execute("""
                    INSERT INTO locations (borough, zipcode) VALUES (?, ?)
                """, (borough, 'Unknown'))
                location_id = cur.lastrowid
            
            # Get coordinates
            latitude = None
            longitude = None
            if pd.notna(row['Latitude']):
                try:
                    latitude = float(row['Latitude'])
                except:
                    pass
            
            if pd.notna(row['Longitude']):
                try:
                    longitude = float(row['Longitude'])
                except:
                    pass
            
            # Get other fields
            occur_time = None
            if pd.notna(row['OCCUR_TIME']):
                occur_time = str(row['OCCUR_TIME'])
            
            precinct = None
            if pd.notna(row['PRECINCT']):
                try:
                    precinct = int(row['PRECINCT'])
                except:
                    pass
            
            jurisdiction_code = None
            if pd.notna(row['JURISDICTION_CODE']):
                try:
                    jurisdiction_code = int(row['JURISDICTION_CODE'])
                except:
                    pass
            
            # Determine murder flag
            murder_flag = 0
            if pd.notna(row['STATISTICAL_MURDER_FLAG']):
                flag_str = str(row['STATISTICAL_MURDER_FLAG']).lower()
                if flag_str == 'true':
                    murder_flag = 1
            
            # Insert shooting record - USING INSERT OR IGNORE to handle any remaining duplicates
            cur.execute("""
                INSERT OR IGNORE INTO shootings 
                (incident_key, occur_time, location_desc_id, precinct, jurisdiction_code,
                 statistical_murder_flag, perp_id, vic_id, location_id, time_id,
                 latitude, longitude)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                incident_key,
                occur_time,
                location_desc_id,
                precinct,
                jurisdiction_code,
                murder_flag,
                perp_id,
                vic_id,
                location_id,
                time_id,
                latitude,
                longitude
            ))
            
            count += 1
            
            if count % 1000 == 0:
                print(f"Processed {count} shooting records...")
                
        except Exception as e:
            if count % 1000 == 0:
                print(f"Error on row {index}: {e}")
            continue
    
    conn.commit()
    print(f"Shooting data loaded successfully! {count} records (skipped {duplicate_count} duplicates)")

def calculate_risk_scores(conn):
    """Calculate risk scores for all locations"""
    cur = conn.cursor()
    
    # Get all locations
    cur.execute("SELECT location_id, borough, zipcode FROM locations")
    locations = cur.fetchall()
    
    total_locations = len(locations)
    print(f"Calculating risk scores for {total_locations} locations...")
    
    # First, clear existing risk scores
    cur.execute("DELETE FROM neighborhood_risk_scores")
    
    for i, (location_id, borough, zipcode) in enumerate(locations):
        # Calculate air quality score (higher pollution = higher risk)
        cur.execute("""
            SELECT AVG(data_value) 
            FROM air_quality 
            WHERE location_id = ?
        """, (location_id,))
        
        air_quality_result = cur.fetchone()
        air_quality_score = air_quality_result[0] if air_quality_result and air_quality_result[0] else 0
        
        # Normalize air quality score (assuming max of 50 ppb for NO2 = 100 points)
        # Handle division by zero
        if air_quality_score > 0:
            air_quality_score = min((air_quality_score / 50) * 100, 100)
        
        # Calculate dog bite score (count per location)
        cur.execute("""
            SELECT COUNT(*) FROM dog_bites WHERE location_id = ?
        """, (location_id,))
        
        dog_bite_result = cur.fetchone()
        dog_bite_count = dog_bite_result[0] if dog_bite_result else 0
        dog_bite_score = min(dog_bite_count * 5, 100)  # Scale to reasonable range
        
        # Calculate shooting score
        cur.execute("""
            SELECT COUNT(*) FROM shootings WHERE location_id = ?
        """, (location_id,))
        
        shooting_result = cur.fetchone()
        shooting_count = shooting_result[0] if shooting_result else 0
        shooting_score = min(shooting_count * 10, 100)  # Scale to reasonable range
        
        # Calculate overall risk score (weighted average)
        overall_score = (
            air_quality_score * 0.3 +  # Air quality weight: 30%
            dog_bite_score * 0.3 +     # Dog bites weight: 30%
            shooting_score * 0.4       # Shootings weight: 40%
        )
        
        # Ensure score is between 0-100
        overall_score = max(0, min(100, overall_score))
        
        # Determine risk level
        if overall_score < 25:
            risk_level = 'low'
        elif overall_score < 50:
            risk_level = 'medium'
        elif overall_score < 75:
            risk_level = 'high'
        else:
            risk_level = 'very high'
        
        # Calculate simplified percentile - FIXED: ensure it's between 0 and 100
        score_percentile = int(overall_score)
        score_percentile = max(0, min(100, score_percentile))  # Clamp between 0-100
        
        # Insert risk score
        cur.execute("""
            INSERT INTO neighborhood_risk_scores 
            (location_id, calculation_date, air_quality_score, dog_bite_score, 
             shooting_score, overall_risk_score, risk_level, score_percentile)
            VALUES (?, DATE('now'), ?, ?, ?, ?, ?, ?)
        """, (location_id, air_quality_score, dog_bite_score, 
              shooting_score, overall_score, risk_level, score_percentile))
        
        if i % 100 == 0:
            print(f"Processed {i}/{total_locations} locations...")
    
    # Update borough summaries
    print("Updating borough summaries...")
    cur.execute("DELETE FROM borough_summaries")
    
    # Get borough data
    cur.execute("""
        SELECT borough FROM locations WHERE borough != 'NYC' GROUP BY borough
    """)
    boroughs = [row[0] for row in cur.fetchall()]
    
    for borough in boroughs:
        # Get stats for this borough
        cur.execute("""
            SELECT 
                COALESCE(SUM(CASE WHEN s.shooting_id IS NOT NULL THEN 1 ELSE 0 END), 0) as total_shootings,
                COALESCE(SUM(CASE WHEN db.bite_id IS NOT NULL THEN 1 ELSE 0 END), 0) as total_dog_bites,
                COALESCE(AVG(aq.data_value), 0) as avg_air_quality,
                COALESCE(AVG(nrs.overall_risk_score), 0) as avg_risk_score
            FROM locations l
            LEFT JOIN shootings s ON l.location_id = s.location_id
            LEFT JOIN dog_bites db ON l.location_id = db.location_id
            LEFT JOIN air_quality aq ON l.location_id = aq.location_id
            LEFT JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.borough = ?
        """, (borough,))
        
        stats = cur.fetchone()
        
        if stats:
            total_shootings, total_dog_bites, avg_air_quality, avg_risk_score = stats
            
            # Get safest and riskiest neighborhoods
            cur.execute("""
                SELECT l.neighborhood_name, nrs.overall_risk_score
                FROM locations l
                JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
                WHERE l.borough = ? AND l.neighborhood_name IS NOT NULL
                ORDER BY nrs.overall_risk_score ASC
                LIMIT 1
            """, (borough,))
            safest = cur.fetchone()
            safest_neighborhood = safest[0] if safest else None
            
            cur.execute("""
                SELECT l.neighborhood_name, nrs.overall_risk_score
                FROM locations l
                JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
                WHERE l.borough = ? AND l.neighborhood_name IS NOT NULL
                ORDER BY nrs.overall_risk_score DESC
                LIMIT 1
            """, (borough,))
            riskiest = cur.fetchone()
            riskiest_neighborhood = riskiest[0] if riskiest else None
            
            # Insert borough summary
            cur.execute("""
                INSERT INTO borough_summaries 
                (borough, summary_date, total_shootings, total_dog_bites, 
                 avg_air_quality, avg_risk_score, safest_neighborhood, riskiest_neighborhood)
                VALUES (?, DATE('now'), ?, ?, ?, ?, ?, ?)
            """, (borough, total_shootings, total_dog_bites, 
                  avg_air_quality, avg_risk_score, safest_neighborhood, riskiest_neighborhood))
    
    conn.commit()
    print("Risk scores calculated and saved!")

def create_indexes(conn):
    """Create performance indexes"""
    cur = conn.cursor()
    
    indexes = [
        # Core indexes
        "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
        "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
        "CREATE INDEX IF NOT EXISTS idx_sessions_token ON sessions(token)",
        "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)",
        
        # Location indexes
        "CREATE INDEX IF NOT EXISTS idx_locations_borough ON locations(borough)",
        "CREATE INDEX IF NOT EXISTS idx_locations_zipcode ON locations(zipcode)",
        
        # Data indexes
        "CREATE INDEX IF NOT EXISTS idx_air_quality_location ON air_quality(location_id)",
        "CREATE INDEX IF NOT EXISTS idx_air_quality_time ON air_quality(time_id)",
        "CREATE INDEX IF NOT EXISTS idx_dog_bites_location ON dog_bites(location_id)",
        "CREATE INDEX IF NOT EXISTS idx_dog_bites_time ON dog_bites(time_id)",
        "CREATE INDEX IF NOT EXISTS idx_shootings_location ON shootings(location_id)",
        "CREATE INDEX IF NOT EXISTS idx_shootings_time ON shootings(time_id)",
        
        # Risk score indexes
        "CREATE INDEX IF NOT EXISTS idx_risk_scores_location ON neighborhood_risk_scores(location_id)",
        "CREATE INDEX IF NOT EXISTS idx_risk_scores_date ON neighborhood_risk_scores(calculation_date)",
        
        # Report indexes
        "CREATE INDEX IF NOT EXISTS idx_safety_reports_user ON safety_reports(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_safety_reports_location ON safety_reports(location_id)",
        "CREATE INDEX IF NOT EXISTS idx_safety_reports_status ON safety_reports(status)",
        
        # Activity log indexes
        "CREATE INDEX IF NOT EXISTS idx_activity_logs_user ON user_activity_logs(user_id)",
        "CREATE INDEX IF NOT EXISTS idx_activity_logs_type ON user_activity_logs(activity_type)",
        
        # Time period indexes
        "CREATE INDEX IF NOT EXISTS idx_time_periods_date ON time_periods(date)",
        "CREATE INDEX IF NOT EXISTS idx_time_periods_year_month ON time_periods(year, month)",
    ]
    
    for idx_sql in indexes:
        try:
            cur.execute(idx_sql)
        except Exception as e:
            print(f"Error creating index: {e}")
    
    conn.commit()
    print("Indexes created successfully!")

def main():
    """Main ETL function"""
    print("Starting NYC Risk Advisor ETL process...")
    
    # Load datasets
    print("Loading datasets...")
    try:
        air_df = pd.read_csv("data/air_quality.csv")
        dogs_df = pd.read_csv("data/dog_bites.csv")
        shootings_df = pd.read_csv("data/shootings.csv")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Please make sure all CSV files are in the data/ directory:")
        print("  - data/air_quality.csv")
        print("  - data/dog_bites.csv")
        print("  - data/shootings.csv")
        return
    
    print(f"Air quality records: {len(air_df)}")
    print(f"Dog bite records: {len(dogs_df)}")
    print(f"Shooting records: {len(shootings_df)}")
    
    # Create database connection
    conn = sqlite3.connect("nyc_risk.db")
    
    # Run ETL steps
    print("\n1. Creating tables...")
    create_tables()
    
    print("\n2. Loading reference data...")
    load_reference_data(conn)
    
    print("\n3. Extracting locations...")
    extract_locations_from_data(conn, air_df, dogs_df, shootings_df)
    
    print("\n4. Loading time periods...")
    load_time_periods(conn, air_df, dogs_df, shootings_df)
    
    print("\n5. Loading air quality data...")
    load_air_quality(conn, air_df)
    
    print("\n6. Loading dog bite data...")
    load_dog_bites(conn, dogs_df)
    
    print("\n7. Loading shooting data...")
    load_shootings(conn, shootings_df)
    
    print("\n8. Calculating risk scores...")
    calculate_risk_scores(conn)
    
    print("\n9. Creating indexes...")
    create_indexes(conn)
    
    conn.close()
    print("\nETL process completed successfully!")
    
    # Print summary statistics
    print("\n=== Database Summary ===")
    conn = sqlite3.connect("nyc_risk.db")
    cur = conn.cursor()
    
    tables = [
        'users', 'locations', 'time_periods', 'air_quality', 
        'dog_bites', 'shootings', 'neighborhood_risk_scores',
        'borough_summaries'
    ]
    
    for table in tables:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()[0]
            print(f"{table}: {count} records")
        except Exception as e:
            print(f"{table}: {e}")
    
    # Show sample risk scores
    print("\n=== Sample Risk Scores ===")
    cur.execute("""
        SELECT l.borough, l.zipcode, l.neighborhood_name, 
               nrs.overall_risk_score, nrs.risk_level
        FROM neighborhood_risk_scores nrs
        JOIN locations l ON nrs.location_id = l.location_id
        WHERE l.borough != 'NYC'
        ORDER BY nrs.overall_risk_score DESC
        LIMIT 10
    """)
    
    print("\nTop 10 Riskiest Locations:")
    for row in cur.fetchall():
        print(f"  {row[0]} - {row[1]} ({row[2]}): {row[3]:.1f} - {row[4]}")
    
    conn.close()

if __name__ == "__main__":
    main()