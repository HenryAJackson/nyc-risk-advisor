# NYC Risk Advisor:
NYC Risk Advisor is a data-driven web application that helps residents, visitors, and city planners assess safety risks across New York City neighborhoods. By integrating multiple public datasets, the app provides comprehensive risk scores that combine environmental, public safety, and community-reported data.

## Data Files
1. **air_quality.csv** - NYC Air Quality data
2. **dog_bites.csv** - NYC Dog Bite incidents  
3. **shootings.csv** - NYPD Shooting incidents

## Source URLs:
- Air Quality: [NYC OpenData - Air Quality](https://data.cityofnewyork.us/Environment/Air-Quality/c3uy-2p5r)
- Dog Bites: [NYC OpenData - Dog Bites](https://data.cityofnewyork.us/Health/DOHMH-Dog-Bite-Data/rsgh-akpg)
- Shootings: [NYC OpenData - NYPD Shooting Incidents](https://data.cityofnewyork.us/Public-Safety/NYPD-Shooting-Incident-Data-Historic-/833y-fsy8)

## ER Diagram:
![ER Diagram Image](ER_Diagram.svg)

## Demo Video:
![Demo Video](video.mp4)

## To set up the database:
1. Check requirements.txt
2. Run: `python etl.py`
3. Database will be created as `nyc_risk.db`

## To run the app:
1. Run: `python app.py`
2. The app will be available at: http://localhost:5000
