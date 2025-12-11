from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import hashlib
import os
import json
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'dev-key-change-in-production'  # Change this for production!
CORS(app)

# Database helper
def get_db():
    conn = sqlite3.connect('nyc_risk.db')
    conn.row_factory = sqlite3.Row
    return conn

# Auth decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Login required'}), 401
        return f(*args, **kwargs)
    return decorated_function

# ========== LANDING PAGE ==========
@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>NYC Risk Advisor</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            .risk-low { background-color: #d4edda; color: #155724; }
            .risk-medium { background-color: #fff3cd; color: #856404; }
            .risk-high { background-color: #f8d7da; color: #721c24; }
            .risk-very-high { background-color: #dc3545; color: white; }
            .gradient-bg { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
            .card-hover { transition: transform 0.3s ease, box-shadow 0.3s ease; }
            .card-hover:hover { transform: translateY(-5px); box-shadow: 0 10px 25px rgba(0,0,0,0.1); }
        </style>
    </head>
    <body class="bg-gray-50">
        <!-- Navigation -->
        <nav class="bg-white shadow-lg">
            <div class="container mx-auto px-4">
                <div class="flex justify-between items-center h-16">
                    <div class="flex items-center">
                        <i class="fas fa-shield-alt text-2xl text-blue-600 mr-3"></i>
                        <span class="text-xl font-bold text-gray-800">NYC Risk Advisor</span>
                    </div>
                    <div class="flex space-x-4">
                        <a href="/" class="text-gray-700 hover:text-blue-600 font-medium">Home</a>
                        <a href="#dashboard" class="text-gray-700 hover:text-blue-600 font-medium">Dashboard</a>
                        <a href="#search" class="text-gray-700 hover:text-blue-600 font-medium">Search</a>
                        <button onclick="toggleAuth()" id="authBtn" class="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700">
                            Sign In
                        </button>
                    </div>
                </div>
            </div>
        </nav>

        <!-- Hero Section -->
        <div class="gradient-bg text-white py-20">
            <div class="container mx-auto px-4 text-center">
                <h1 class="text-5xl font-bold mb-6">Stay Safe in NYC</h1>
                <p class="text-xl mb-8 max-w-2xl mx-auto">
                    Get real-time risk assessments for New York City neighborhoods based on air quality, safety incidents, and community reports.
                </p>
                <div class="max-w-md mx-auto">
                    <div class="flex">
                        <input type="text" id="searchInput" placeholder="Enter ZIP code (e.g., 10001)" 
                               class="flex-grow px-4 py-3 rounded-l-lg text-gray-800"
                               onkeypress="if(event.key === 'Enter') searchLocation()">
                        <button onclick="searchLocation()" class="bg-white text-blue-600 px-6 py-3 rounded-r-lg font-semibold hover:bg-gray-100">
                            <i class="fas fa-search"></i> Search
                        </button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Auth Modal -->
        <div id="authModal" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
            <div class="flex items-center justify-center min-h-screen">
                <div class="bg-white rounded-xl shadow-2xl w-full max-w-md p-8 mx-4">
                    <div class="flex justify-between items-center mb-6">
                        <h2 class="text-2xl font-bold" id="authTitle">Sign In</h2>
                        <button onclick="toggleAuth()" class="text-gray-500 hover:text-gray-700">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    
                    <div id="authForms">
                        <!-- Login Form -->
                        <div id="loginForm">
                            <div class="mb-4">
                                <input type="text" id="loginEmail" placeholder="Email" class="w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                            </div>
                            <div class="mb-6">
                                <input type="password" id="loginPassword" placeholder="Password" 
                                       class="w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                                       onkeypress="if(event.key === 'Enter') login()">
                            </div>
                            <button onclick="login()" class="w-full bg-blue-600 text-white py-3 rounded-lg font-semibold hover:bg-blue-700 mb-4">
                                Sign In
                            </button>
                            <p class="text-center text-gray-600">
                                Don't have an account? 
                                <button onclick="showRegister()" class="text-blue-600 hover:underline">Sign up</button>
                            </p>
                        </div>
                        
                        <!-- Register Form -->
                        <div id="registerForm" class="hidden">
                            <div class="mb-4">
                                <input type="text" id="registerName" placeholder="Full Name" class="w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                            </div>
                            <div class="mb-4">
                                <input type="email" id="registerEmail" placeholder="Email" class="w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500">
                            </div>
                            <div class="mb-6">
                                <input type="password" id="registerPassword" placeholder="Password (min 6 characters)" 
                                       class="w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                                       onkeypress="if(event.key === 'Enter') register()">
                            </div>
                            <button onclick="register()" class="w-full bg-green-600 text-white py-3 rounded-lg font-semibold hover:bg-green-700 mb-4">
                                Create Account
                            </button>
                            <p class="text-center text-gray-600">
                                Already have an account? 
                                <button onclick="showLogin()" class="text-blue-600 hover:underline">Sign in</button>
                            </p>
                        </div>
                    </div>
                    <div id="authMessage" class="mt-4 text-center text-sm"></div>
                </div>
            </div>
        </div>

        <!-- Main Content -->
        <div class="container mx-auto px-4 py-12">
            <!-- Dashboard Section -->
            <section id="dashboard" class="mb-16">
                <h2 class="text-3xl font-bold text-gray-800 mb-8 text-center">NYC Risk Dashboard</h2>
                
                <div class="grid grid-cols-1 md:grid-cols-3 gap-8 mb-8">
                    <!-- Borough Rankings -->
                    <div class="bg-white rounded-xl shadow-lg p-6 card-hover">
                        <h3 class="text-xl font-bold text-gray-800 mb-4">
                            <i class="fas fa-trophy text-yellow-500 mr-2"></i> Borough Rankings
                        </h3>
                        <div id="boroughRankings" class="space-y-3">
                            <div class="animate-pulse">
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded"></div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Top Risky Areas -->
                    <div class="bg-white rounded-xl shadow-lg p-6 card-hover">
                        <h3 class="text-xl font-bold text-gray-800 mb-4">
                            <i class="fas fa-exclamation-triangle text-red-500 mr-2"></i> High Risk Areas
                        </h3>
                        <div id="topRisky" class="space-y-3">
                            <div class="animate-pulse">
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded"></div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Quick Stats -->
                    <div class="bg-white rounded-xl shadow-lg p-6 card-hover">
                        <h3 class="text-xl font-bold text-gray-800 mb-4">
                            <i class="fas fa-chart-bar text-blue-500 mr-2"></i> Quick Stats
                        </h3>
                        <div id="quickStats">
                            <div class="animate-pulse">
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded mb-2"></div>
                                <div class="h-4 bg-gray-200 rounded"></div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Risk Trends Chart -->
                <div class="bg-white rounded-xl shadow-lg p-6 mb-8 card-hover">
                    <h3 class="text-xl font-bold text-gray-800 mb-6">
                        <i class="fas fa-chart-line text-purple-500 mr-2"></i> Risk Trends
                    </h3>
                    <div class="flex space-x-4 mb-6">
                        <button onclick="loadTrend('shootings')" class="px-4 py-2 bg-blue-100 text-blue-700 rounded-lg hover:bg-blue-200">Shootings</button>
                        <button onclick="loadTrend('dog_bites')" class="px-4 py-2 bg-green-100 text-green-700 rounded-lg hover:bg-green-200">Dog Bites</button>
                        <button onclick="loadTrend('air_quality')" class="px-4 py-2 bg-yellow-100 text-yellow-700 rounded-lg hover:bg-yellow-200">Air Quality</button>
                    </div>
                    <div class="h-64 flex items-center justify-center border rounded-lg">
                        <canvas id="trendChart"></canvas>
                    </div>
                </div>
            </section>

            <!-- Search Section -->
            <section id="search" class="mb-16">
                <h2 class="text-3xl font-bold text-gray-800 mb-8 text-center">Search & Compare</h2>
                
                <!-- Search Results -->
                <div id="searchResults" class="mb-8">
                    <div class="text-center text-gray-500 py-12">
                        <i class="fas fa-search text-4xl mb-4 text-gray-300"></i>
                        <p>Enter a ZIP code or borough name to see risk assessments</p>
                    </div>
                </div>
                
                <!-- Submit Report (Logged in users only) -->
                <div id="reportSection" class="bg-white rounded-xl shadow-lg p-6 hidden card-hover">
                    <h3 class="text-xl font-bold text-gray-800 mb-4">
                        <i class="fas fa-flag text-orange-500 mr-2"></i> Submit Safety Report
                    </h3>
                    <div class="space-y-4">
                        <input type="text" id="reportTitle" placeholder="Title (e.g., Broken Streetlight)" class="w-full px-4 py-3 border rounded-lg">
                        <textarea id="reportDescription" placeholder="Description of the issue..." rows="3" class="w-full px-4 py-3 border rounded-lg"></textarea>
                        <div class="flex space-x-4">
                            <select id="reportSeverity" class="flex-grow px-4 py-3 border rounded-lg">
                                <option value="">Select Severity</option>
                                <option value="1">1 - Minor</option>
                                <option value="2">2 - Low</option>
                                <option value="3">3 - Moderate</option>
                                <option value="4">4 - High</option>
                                <option value="5">5 - Critical</option>
                            </select>
                            <select id="reportType" class="flex-grow px-4 py-3 border rounded-lg">
                                <option value="">Report Type</option>
                                <option value="hazard">Hazard</option>
                                <option value="incident">Incident</option>
                                <option value="general">General Concern</option>
                                <option value="positive">Positive Observation</option>
                            </select>
                        </div>
                        <button onclick="submitReport()" class="w-full bg-orange-600 text-white py-3 rounded-lg font-semibold hover:bg-orange-700">
                            <i class="fas fa-paper-plane mr-2"></i> Submit Report
                        </button>
                    </div>
                </div>
                
                <!-- User Reports -->
                <div id="userReports" class="hidden">
                    <h3 class="text-2xl font-bold text-gray-800 mb-6">Your Reports</h3>
                    <div id="reportsList"></div>
                </div>
            </section>
        </div>

        <!-- Footer -->
        <footer class="bg-gray-800 text-white py-8">
            <div class="container mx-auto px-4 text-center">
                <p class="mb-4">NYC Risk Advisor &copy; 2024 - Combining public data for community safety</p>
                <p class="text-gray-400 text-sm">Data Sources: NYC OpenData - Air Quality, Dog Bites, and NYPD Shooting Incidents</p>
            </div>
        </footer>

        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <script>
            let currentUser = null;
            let trendChart = null;

            // Auth functions
            function toggleAuth() {
                const modal = document.getElementById('authModal');
                modal.classList.toggle('hidden');
                if (!modal.classList.contains('hidden')) {
                    showLogin();
                }
            }

            function showLogin() {
                document.getElementById('loginForm').classList.remove('hidden');
                document.getElementById('registerForm').classList.add('hidden');
                document.getElementById('authTitle').textContent = 'Sign In';
                document.getElementById('authMessage').textContent = '';
            }

            function showRegister() {
                document.getElementById('loginForm').classList.add('hidden');
                document.getElementById('registerForm').classList.remove('hidden');
                document.getElementById('authTitle').textContent = 'Create Account';
                document.getElementById('authMessage').textContent = '';
            }

            async function login() {
                const email = document.getElementById('loginEmail').value;
                const password = document.getElementById('loginPassword').value;
                
                if (!email || !password) {
                    showMessage('Please fill in all fields', 'error');
                    return;
                }

                try {
                    const response = await fetch('/api/login', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ email, password })
                    });
                    
                    const data = await response.json();
                    
                    if (response.ok) {
                        currentUser = data.user;
                        document.getElementById('authBtn').textContent = 'My Account';
                        toggleAuth();
                        loadDashboard();
                        checkAuthState();
                        showMessage('Login successful!', 'success');
                    } else {
                        showMessage(data.error || 'Login failed', 'error');
                    }
                } catch (error) {
                    showMessage('Network error: ' + error.message, 'error');
                }
            }

            async function register() {
                const name = document.getElementById('registerName').value;
                const email = document.getElementById('registerEmail').value;
                const password = document.getElementById('registerPassword').value;
                
                if (!name || !email || !password) {
                    showMessage('Please fill in all fields', 'error');
                    return;
                }

                if (password.length < 6) {
                    showMessage('Password must be at least 6 characters', 'error');
                    return;
                }

                try {
                    const response = await fetch('/api/register', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ name, email, password })
                    });
                    
                    const data = await response.json();
                    
                    if (response.ok) {
                        showMessage('Account created successfully! Please sign in.', 'success');
                        showLogin();
                    } else {
                        showMessage(data.error || 'Registration failed', 'error');
                    }
                } catch (error) {
                    showMessage('Network error: ' + error.message, 'error');
                }
            }

            function showMessage(message, type) {
                const messageEl = document.getElementById('authMessage');
                messageEl.textContent = message;
                messageEl.className = 'mt-4 text-center text-sm ' + 
                    (type === 'error' ? 'text-red-600' : 'text-green-600');
            }

            // Dashboard functions
            async function loadDashboard() {
                await loadBoroughRankings();
                await loadTopRisky();
                await loadQuickStats();
                await loadTrend('shootings');
            }

            async function loadBoroughRankings() {
                try {
                    const response = await fetch('/api/dashboard/boroughs');
                    const data = await response.json();
                    
                    let html = '';
                    data.forEach((borough, index) => {
                        const riskClass = getRiskClass(borough.avg_risk_score);
                        html += `
                            <div class="flex items-center justify-between p-3 ${riskClass} rounded-lg mb-2">
                                <div class="flex items-center">
                                    <span class="font-bold text-lg mr-3">${index + 1}</span>
                                    <span class="font-semibold">${borough.borough}</span>
                                </div>
                                <span class="font-bold">${borough.avg_risk_score.toFixed(1)}</span>
                            </div>
                        `;
                    });
                    
                    document.getElementById('boroughRankings').innerHTML = html;
                } catch (error) {
                    console.error('Error loading borough rankings:', error);
                }
            }

            async function loadTopRisky() {
                try {
                    const response = await fetch('/api/dashboard/risky');
                    const data = await response.json();
                    
                    let html = '';
                    data.forEach(location => {
                        const riskClass = getRiskClass(location.overall_risk_score);
                        html += `
                            <div class="p-3 ${riskClass} rounded-lg mb-2">
                                <div class="font-semibold">${location.borough} - ${location.zipcode}</div>
                                <div class="text-sm">Score: ${location.overall_risk_score.toFixed(1)} (${location.risk_level})</div>
                            </div>
                        `;
                    });
                    
                    document.getElementById('topRisky').innerHTML = html;
                } catch (error) {
                    console.error('Error loading top risky:', error);
                }
            }

            async function loadQuickStats() {
                try {
                    const response = await fetch('/api/dashboard/stats');
                    const data = await response.json();
                    
                    document.getElementById('quickStats').innerHTML = `
                        <div class="space-y-3">
                            <div class="flex justify-between">
                                <span>Locations Monitored:</span>
                                <span class="font-bold">${data.locations}</span>
                            </div>
                            <div class="flex justify-between">
                                <span>Total Incidents:</span>
                                <span class="font-bold">${data.total_incidents.toLocaleString()}</span>
                            </div>
                            <div class="flex justify-between">
                                <span>Community Reports:</span>
                                <span class="font-bold">${data.reports}</span>
                            </div>
                        </div>
                    `;
                } catch (error) {
                    console.error('Error loading quick stats:', error);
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
                    
                    // Prepare chart data
                    const labels = data.trends.map(t => t.month_year || t.date || '');
                    const values = data.trends.map(t => t.value || t.count || 0);
                    
                    trendChart = new Chart(ctx, {
                        type: 'line',
                        data: {
                            labels: labels,
                            datasets: [{
                                label: metric.replace('_', ' ').toUpperCase(),
                                data: values,
                                borderColor: 'rgb(59, 130, 246)',
                                backgroundColor: 'rgba(59, 130, 246, 0.1)',
                                fill: true,
                                tension: 0.4
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {
                                legend: {
                                    display: true,
                                    position: 'top'
                                }
                            },
                            scales: {
                                y: {
                                    beginAtZero: true,
                                    grid: {
                                        display: true
                                    }
                                },
                                x: {
                                    grid: {
                                        display: false
                                    }
                                }
                            }
                        }
                    });
                    
                } catch (error) {
                    console.error('Error loading trend:', error);
                }
            }

            // Search functions
            async function searchLocation() {
                const query = document.getElementById('searchInput').value.trim();
                if (!query) {
                    document.getElementById('searchResults').innerHTML = `
                        <div class="bg-yellow-100 border border-yellow-400 text-yellow-700 px-4 py-3 rounded">
                            Please enter a ZIP code or borough name
                        </div>
                    `;
                    return;
                }
                
                // Determine if query is zipcode or borough
                const isZipCode = /^\d{5}$/.test(query);
                const endpoint = isZipCode ? `/api/search/zipcode/${query}` : `/api/search/borough/${query.toUpperCase()}`;
                
                // Show loading
                document.getElementById('searchResults').innerHTML = `
                    <div class="text-center py-8">
                        <i class="fas fa-spinner fa-spin text-2xl text-blue-500"></i>
                        <p class="mt-2">Searching for "${query}"...</p>
                    </div>
                `;
                
                try {
                    const response = await fetch(endpoint);
                    const data = await response.json();
                    
                    if (response.ok) {
                        displaySearchResults(data);
                        // Scroll to results
                        document.getElementById('search').scrollIntoView({ behavior: 'smooth' });
                    } else {
                        document.getElementById('searchResults').innerHTML = `
                            <div class="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                                ${data.error || 'No results found for "' + query + '"'}
                            </div>
                        `;
                    }
                } catch (error) {
                    console.error('Search error:', error);
                    document.getElementById('searchResults').innerHTML = `
                        <div class="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                            Search error: ${error.message}
                        </div>
                    `;
                }
            }

            function displaySearchResults(data) {
                let html = '';
                
                if (data.locations && data.locations.length > 0) {
                    data.locations.forEach(location => {
                        const riskScore = location.overall_risk_score || 0;
                        const riskClass = getRiskClass(riskScore);
                        const riskLevel = location.risk_level || 'unknown';
                        
                        html += `
                            <div class="bg-white rounded-xl shadow-lg p-6 mb-6 card-hover">
                                <div class="flex justify-between items-start mb-4">
                                    <div>
                                        <h3 class="text-xl font-bold text-gray-800">
                                            ${location.borough} ${location.zipcode ? '- ' + location.zipcode : ''}
                                        </h3>
                                        ${location.neighborhood_name ? 
                                            `<p class="text-gray-600">${location.neighborhood_name}</p>` : ''}
                                    </div>
                                    <div class="text-right">
                                        <div class="${riskClass} px-4 py-2 rounded-lg font-bold text-lg">
                                            ${riskScore.toFixed(1)}
                                        </div>
                                        <p class="text-sm text-gray-600 mt-1">${riskLevel.toUpperCase()}</p>
                                    </div>
                                </div>
                                
                                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                                    <div class="bg-blue-50 p-4 rounded-lg">
                                        <div class="text-sm text-blue-600 font-semibold">AIR QUALITY</div>
                                        <div class="text-2xl font-bold">${(location.air_quality_score || 0).toFixed(1)}</div>
                                    </div>
                                    <div class="bg-yellow-50 p-4 rounded-lg">
                                        <div class="text-sm text-yellow-600 font-semibold">DOG BITES</div>
                                        <div class="text-2xl font-bold">${(location.dog_bite_score || 0).toFixed(1)}</div>
                                    </div>
                                    <div class="bg-red-50 p-4 rounded-lg">
                                        <div class="text-sm text-red-600 font-semibold">SHOOTINGS</div>
                                        <div class="text-2xl font-bold">${(location.shooting_score || 0).toFixed(1)}</div>
                                    </div>
                                </div>
                                
                                <div class="flex justify-between items-center">
                                    <div>
                                        <p class="text-sm text-gray-600">
                                            <i class="fas fa-calendar-alt mr-1"></i>
                                            Updated: ${new Date().toLocaleDateString()}
                                        </p>
                                    </div>
                                    ${currentUser ? `
                                        <button onclick="setReportLocation('${location.borough}', '${location.zipcode}')" 
                                                class="bg-orange-600 text-white px-4 py-2 rounded-lg hover:bg-orange-700">
                                            <i class="fas fa-flag mr-2"></i>Report Issue
                                        </button>
                                    ` : ''}
                                </div>
                            </div>
                        `;
                    });
                } else if (data.borough) {
                    // Borough summary view
                    html += `
                        <div class="bg-white rounded-xl shadow-lg p-6 mb-6">
                            <h2 class="text-2xl font-bold text-gray-800 mb-4">${data.borough} Summary</h2>
                            ${data.summary ? `
                                <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                                    <div class="bg-gray-50 p-4 rounded-lg">
                                        <div class="text-sm text-gray-600">Total Shootings</div>
                                        <div class="text-2xl font-bold">${data.summary.total_shootings || 0}</div>
                                    </div>
                                    <div class="bg-gray-50 p-4 rounded-lg">
                                        <div class="text-sm text-gray-600">Dog Bites</div>
                                        <div class="text-2xl font-bold">${data.summary.total_dog_bites || 0}</div>
                                    </div>
                                    <div class="bg-gray-50 p-4 rounded-lg">
                                        <div class="text-sm text-gray-600">Avg Air Quality</div>
                                        <div class="text-2xl font-bold">${(data.summary.avg_air_quality || 0).toFixed(1)}</div>
                                    </div>
                                    <div class="bg-gray-50 p-4 rounded-lg">
                                        <div class="text-sm text-gray-600">Avg Risk Score</div>
                                        <div class="text-2xl font-bold">${(data.summary.avg_risk_score || 0).toFixed(1)}</div>
                                    </div>
                                </div>
                            ` : ''}
                        </div>
                    `;
                } else {
                    html = '<div class="text-center py-8 text-gray-500">No results found</div>';
                }
                
                document.getElementById('searchResults').innerHTML = html;
                if (currentUser && data.locations && data.locations.length > 0) {
                    document.getElementById('reportSection').classList.remove('hidden');
                }
            }

            function setReportLocation(borough, zipcode) {
                // This would set the location for the report form
                // In a full implementation, you'd store this and pre-fill the form
                document.getElementById('reportSection').scrollIntoView({ behavior: 'smooth' });
            }

            async function submitReport() {
                if (!currentUser) {
                    alert('Please login to submit a report');
                    return;
                }
                
                const title = document.getElementById('reportTitle').value;
                const description = document.getElementById('reportDescription').value;
                const severity = document.getElementById('reportSeverity').value;
                const type = document.getElementById('reportType').value;
                
                if (!title || !description || !severity || !type) {
                    alert('Please fill in all report fields');
                    return;
                }
                
                try {
                    const response = await fetch('/api/reports', {
                        method: 'POST',
                        headers: { 
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            title,
                            description,
                            severity: parseInt(severity),
                            type,
                            borough: 'MANHATTAN', // In real app, get from location context
                            zipcode: '10001'
                        })
                    });
                    
                    const data = await response.json();
                    
                    if (response.ok) {
                        alert('Report submitted successfully!');
                        // Clear form
                        document.getElementById('reportTitle').value = '';
                        document.getElementById('reportDescription').value = '';
                        document.getElementById('reportSeverity').value = '';
                        document.getElementById('reportType').value = '';
                        // Reload user reports
                        loadUserReports();
                    } else {
                        alert('Error: ' + (data.error || 'Failed to submit report'));
                    }
                } catch (error) {
                    alert('Network error: ' + error.message);
                }
            }

            // Utility functions
            function getRiskClass(score) {
                if (score < 25) return 'risk-low';
                if (score < 50) return 'risk-medium';
                if (score < 75) return 'risk-high';
                return 'risk-very-high';
            }

            function checkAuthState() {
                // Check if user is logged in
                fetch('/api/check-auth')
                    .then(response => response.json())
                    .then(data => {
                        if (data.authenticated) {
                            currentUser = data.user;
                            document.getElementById('authBtn').textContent = 'My Account';
                            document.getElementById('userReports').classList.remove('hidden');
                            loadUserReports();
                        }
                    })
                    .catch(() => {});
            }

            async function loadUserReports() {
                if (!currentUser) return;
                
                try {
                    const response = await fetch('/api/reports/my');
                    
                    const data = await response.json();
                    
                    if (response.ok && data.reports.length > 0) {
                        let html = '<h3 class="text-xl font-bold mb-4">Your Recent Reports</h3>';
                        data.reports.slice(0, 5).forEach(report => {
                            html += `
                                <div class="bg-white border rounded-lg p-4 mb-3">
                                    <div class="flex justify-between items-start">
                                        <div>
                                            <h4 class="font-bold">${report.title}</h4>
                                            <p class="text-sm text-gray-600">${report.description.substring(0, 100)}...</p>
                                        </div>
                                        <span class="px-2 py-1 text-xs rounded ${report.status === 'verified' ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'}">
                                            ${report.status}
                                        </span>
                                    </div>
                                    <div class="text-xs text-gray-500 mt-2">
                                        Submitted: ${new Date(report.created_at).toLocaleDateString()}
                                    </div>
                                </div>
                            `;
                        });
                        
                        document.getElementById('reportsList').innerHTML = html;
                        document.getElementById('userReports').classList.remove('hidden');
                    }
                } catch (error) {
                    console.error('Error loading user reports:', error);
                }
            }

            // Initialize
            document.addEventListener('DOMContentLoaded', () => {
                loadDashboard();
                checkAuthState();
                
                // Add Enter key support for search
                document.getElementById('searchInput').addEventListener('keypress', function(e) {
                    if (e.key === 'Enter') {
                        searchLocation();
                    }
                });
            });
        </script>
    </body>
    </html>
    '''

# ========== API ENDPOINTS ==========

@app.route('/api/check-auth')
def check_auth():
    """Check if user is authenticated"""
    if 'user_id' in session:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT user_id, username, email FROM users WHERE user_id = ?", (session['user_id'],))
        user = cur.fetchone()
        conn.close()
        
        if user:
            return jsonify({
                'authenticated': True,
                'user': dict(user)
            })
    
    return jsonify({'authenticated': False})

@app.route('/api/register', methods=['POST'])
def register():
    """Register new user"""
    data = request.json
    
    # Validate input
    if not all(k in data for k in ['name', 'email', 'password']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    if len(data['password']) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Check if user exists
        cur.execute("SELECT user_id FROM users WHERE email = ?", (data['email'],))
        if cur.fetchone():
            return jsonify({'error': 'Email already registered'}), 409
        
        # Hash password
        password_hash = hashlib.sha256(data['password'].encode()).hexdigest()
        
        # Create user
        cur.execute("""
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (data['name'], data['email'], password_hash))
        
        user_id = cur.lastrowid
        
        # Create user profile
        cur.execute("""
            INSERT OR IGNORE INTO user_profiles (user_id, full_name)
            VALUES (?, ?)
        """, (user_id, data['name']))
        
        # Log activity - FIXED: use 'login' instead of 'register' (since 'register' isn't in the constraint)
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, ip_address, activity_details)
            VALUES (?, ?, ?, ?)
        """, (user_id, 'login', request.remote_addr, json.dumps({'action': 'register'})))
        
        conn.commit()
        
        return jsonify({
            'message': 'Registration successful',
            'user_id': user_id
        }), 201
        
    except sqlite3.IntegrityError as e:
        return jsonify({'error': f'Database error: {str(e)}'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/login', methods=['POST'])
def login():
    """User login"""
    data = request.json
    
    if not all(k in data for k in ['email', 'password']):
        return jsonify({'error': 'Missing email or password'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get user with hashed password
        password_hash = hashlib.sha256(data['password'].encode()).hexdigest()
        cur.execute("""
            SELECT user_id, username, email FROM users 
            WHERE email = ? AND password_hash = ? AND is_active = 1
        """, (data['email'], password_hash))
        
        user = cur.fetchone()
        if not user:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Create session
        session['user_id'] = user['user_id']
        
        # Log activity
        cur.execute("""
            INSERT INTO user_activity_logs (user_id, activity_type, ip_address)
            VALUES (?, ?, ?)
        """, (user['user_id'], 'login', request.remote_addr))
        
        conn.commit()
        
        return jsonify({
            'message': 'Login successful',
            'user': dict(user)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/logout', methods=['POST'])
def logout():
    """User logout"""
    if 'user_id' in session:
        try:
            conn = get_db()
            cur = conn.cursor()
            
            # Log activity
            cur.execute("""
                INSERT INTO user_activity_logs (user_id, activity_type, ip_address)
                VALUES (?, ?, ?)
            """, (session['user_id'], 'logout', request.remote_addr))
            
            conn.commit()
        except:
            pass
        
        session.clear()
    
    return jsonify({'message': 'Logged out successfully'})

# ========== DASHBOARD ENDPOINTS ==========

@app.route('/api/dashboard/stats')
def dashboard_stats():
    """Get dashboard statistics"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        # Get counts
        cur.execute("SELECT COUNT(*) FROM locations")
        locations = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*) FROM shootings")
        shootings = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*) FROM dog_bites")
        dog_bites = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*) FROM safety_reports WHERE status = 'verified'")
        reports = cur.fetchone()[0] or 0
        
        return jsonify({
            'locations': locations,
            'total_incidents': shootings + dog_bites,
            'reports': reports
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/dashboard/boroughs')
def borough_rankings():
    """Get borough risk rankings"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        cur.execute("""
            SELECT borough, AVG(overall_risk_score) as avg_risk_score
            FROM neighborhood_risk_scores nrs
            JOIN locations l ON nrs.location_id = l.location_id
            WHERE l.borough != 'NYC' AND l.borough != 'Unknown'
            GROUP BY l.borough
            ORDER BY avg_risk_score DESC
        """)
        
        boroughs = [dict(row) for row in cur.fetchall()]
        return jsonify(boroughs)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/dashboard/risky')
def top_risky():
    """Get top risky locations"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        cur.execute("""
            SELECT l.borough, l.zipcode, nrs.overall_risk_score, nrs.risk_level
            FROM neighborhood_risk_scores nrs
            JOIN locations l ON nrs.location_id = l.location_id
            WHERE l.borough != 'NYC' AND l.zipcode != 'Unknown' AND l.zipcode != ''
            ORDER BY nrs.overall_risk_score DESC
            LIMIT 5
        """)
        
        locations = [dict(row) for row in cur.fetchall()]
        return jsonify(locations)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/dashboard/trends/<metric>')
def trend_data(metric):
    """Get trend data for a metric"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        trends = []
        
        if metric == 'shootings':
            # Get shootings by month
            cur.execute("""
                SELECT tp.year, tp.month, COUNT(*) as count
                FROM shootings s
                JOIN time_periods tp ON s.time_id = tp.time_id
                WHERE tp.year IS NOT NULL
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
                LIMIT 24
            """)
            for row in cur.fetchall():
                month_year = f"{row['year']}-{row['month']:02d}"
                trends.append({'month_year': month_year, 'value': row['count']})
        
        elif metric == 'dog_bites':
            # Get dog bites by month
            cur.execute("""
                SELECT tp.year, tp.month, COUNT(*) as count
                FROM dog_bites db
                JOIN time_periods tp ON db.time_id = tp.time_id
                WHERE tp.year IS NOT NULL
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
                LIMIT 24
            """)
            for row in cur.fetchall():
                month_year = f"{row['year']}-{row['month']:02d}"
                trends.append({'month_year': month_year, 'value': row['count']})
        
        elif metric == 'air_quality':
            # Get average air quality by month
            cur.execute("""
                SELECT tp.year, tp.month, AVG(aq.data_value) as avg_value
                FROM air_quality aq
                JOIN time_periods tp ON aq.time_id = tp.time_id
                WHERE tp.year IS NOT NULL AND aq.indicator_id = 375
                GROUP BY tp.year, tp.month
                ORDER BY tp.year, tp.month
                LIMIT 24
            """)
            for row in cur.fetchall():
                month_year = f"{row['year']}-{row['month']:02d}"
                trends.append({'month_year': month_year, 'value': row['avg_value'] or 0})
        
        # If still no data, check if strftime works differently
        if not trends:
            trends = get_trends_alternative_method(conn, metric)
        
        print(f"Trend data for {metric}: {len(trends)} points")  # Debug
        
        return jsonify({'metric': metric, 'trends': trends})
    except Exception as e:
        print(f"Error in trend_data: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'metric': metric, 'trends': []})
    finally:
        conn.close()

def get_trends_alternative_method(conn, metric):
    """Alternative method to get trends if main query fails"""
    cur = conn.cursor()
    trends = []
    
    try:
        if metric == 'shootings':
            cur.execute("""
                SELECT year, month, COUNT(*) as count 
                FROM (
                    SELECT tp.year, tp.month
                    FROM shootings s
                    JOIN time_periods tp ON s.time_id = tp.time_id
                ) 
                GROUP BY year, month 
                ORDER BY year, month
                LIMIT 24
            """)
        elif metric == 'dog_bites':
            cur.execute("""
                SELECT year, month, COUNT(*) as count 
                FROM (
                    SELECT tp.year, tp.month
                    FROM dog_bites db
                    JOIN time_periods tp ON db.time_id = tp.time_id
                ) 
                GROUP BY year, month 
                ORDER BY year, month
                LIMIT 24
            """)
        elif metric == 'air_quality':
            cur.execute("""
                SELECT year, month, AVG(value) as avg_value 
                FROM (
                    SELECT tp.year, tp.month, aq.data_value as value
                    FROM air_quality aq
                    JOIN time_periods tp ON aq.time_id = tp.time_id
                    WHERE aq.indicator_id = 375
                ) 
                GROUP BY year, month 
                ORDER BY year, month
                LIMIT 24
            """)
        
        for row in cur.fetchall():
            month_year = f"{row[0]}-{row[1]:02d}"
            value = row[2]
            trends.append({'month_year': month_year, 'value': value})
            
    except Exception as e:
        print(f"Alternative method also failed: {e}")
    
    return trends

# ========== SEARCH ENDPOINTS ==========

@app.route('/api/search/zipcode/<zipcode>')
def search_zipcode(zipcode):
    """Search by ZIP code"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        # Find locations with this zipcode
        cur.execute("""
            SELECT l.*, nrs.*
            FROM locations l
            LEFT JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.zipcode = ?
            ORDER BY nrs.overall_risk_score DESC
        """, (zipcode,))
        
        locations = []
        for row in cur.fetchall():
            location = dict(row)
            locations.append(location)
        
        if not locations:
            return jsonify({'error': f'No locations found for ZIP code {zipcode}'}), 404
        
        return jsonify({'locations': locations})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/search/borough/<borough>')
def search_borough(borough):
    """Search by borough"""
    conn = get_db()
    cur = conn.cursor()
    
    try:
        # Get borough summary
        cur.execute("""
            SELECT * FROM borough_summaries 
            WHERE borough = ? 
            ORDER BY summary_date DESC 
            LIMIT 1
        """, (borough,))
        
        summary_row = cur.fetchone()
        summary = dict(summary_row) if summary_row else None
        
        # Get locations in borough
        cur.execute("""
            SELECT l.*, nrs.*
            FROM locations l
            LEFT JOIN neighborhood_risk_scores nrs ON l.location_id = nrs.location_id
            WHERE l.borough = ?
            ORDER BY nrs.overall_risk_score DESC
            LIMIT 10
        """, (borough,))
        
        locations = [dict(row) for row in cur.fetchall()]
        
        return jsonify({
            'borough': borough,
            'summary': summary,
            'locations': locations
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

# ========== REPORT ENDPOINTS ==========

@app.route('/api/reports', methods=['POST'])
def submit_report():
    """Submit a safety report"""
    # Check if user is logged in via session
    if 'user_id' not in session:
        return jsonify({'error': 'Login required'}), 401
    
    data = request.json
    
    # Validate input
    required_fields = ['title', 'description', 'severity', 'type', 'borough', 'zipcode']
    if not all(field in data for field in required_fields):
        return jsonify({'error': 'Missing required fields'}), 400
    
    if not 1 <= data['severity'] <= 5:
        return jsonify({'error': 'Severity must be between 1 and 5'}), 400
    
    try:
        conn = get_db()
        cur = conn.cursor()
        
        # Get location_id
        cur.execute("""
            SELECT location_id FROM locations 
            WHERE borough = ? AND zipcode = ?
            LIMIT 1
        """, (data['borough'], data['zipcode']))
        
        location = cur.fetchone()
        if not location:
            # Create location if it doesn't exist
            cur.execute("""
                INSERT INTO locations (borough, zipcode) VALUES (?, ?)
            """, (data['borough'], data['zipcode']))
            location_id = cur.lastrowid
        else:
            location_id = location[0]
        
        # Insert report
        cur.execute("""
            INSERT INTO safety_reports 
            (user_id, location_id, report_type, title, description, severity, report_date, status)
            VALUES (?, ?, ?, ?, ?, ?, DATE('now'), 'pending')
        """, (session['user_id'], location_id, data['type'], 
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
            INSERT INTO user_activity_logs (user_id, activity_type, activity_details)
            VALUES (?, ?, ?)
        """, (session['user_id'], 'report_submit', 
              json.dumps({'report_id': report_id, 'type': data['type']})))
        
        conn.commit()
        
        return jsonify({
            'message': 'Report submitted successfully',
            'report_id': report_id
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/reports/my')
def get_my_reports():
    """Get user's reports"""
    if 'user_id' not in session:
        return jsonify({'error': 'Login required'}), 401
    
    conn = get_db()
    cur = conn.cursor()
    
    try:
        cur.execute("""
            SELECT sr.*, l.borough, l.zipcode
            FROM safety_reports sr
            JOIN locations l ON sr.location_id = l.location_id
            WHERE sr.user_id = ?
            ORDER BY sr.created_at DESC
            LIMIT 10
        """, (session['user_id'],))
        
        reports = [dict(row) for row in cur.fetchall()]
        return jsonify({'reports': reports})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()

if __name__ == '__main__':
    print("Starting NYC Risk Advisor...")
    print("Access the app at: http://localhost:5000")
    app.run(debug=True, port=5000)