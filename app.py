import os
import json
import firebase_admin
from firebase_admin import credentials, db
from flask import Flask, request, jsonify

# --- Firebase Configuration from Environment Variables ---
# 1. Get the Database URL from an environment variable
FIREBASE_DATABASE_URL = os.getenv('FIREBASE_DATABASE_URL')

# 2. Get the Service Account Key from an environment variable
#    This is a string of the JSON content, so we need to load it
service_account_info_str = os.getenv('SERVICE_ACCOUNT_KEY_JSON')
service_account_info = json.loads(service_account_info_str)

cred = credentials.Certificate(service_account_info)
firebase_admin.initialize_app(cred, {
    'databaseURL': FIREBASE_DATABASE_URL
})

app = Flask(__name__)

# --- The rest of your code is the same ---

# In-memory data stores (use a real DB for production)
rides = {}
bike_status = {
    "bike_123": {"status": "docked", "dock_id": "dock_A"},
    "bike_456": {"status": "docked", "dock_id": "dock_B"}
}

def send_unlock_command(dock_id):
    try:
        ref = db.reference(f'docks/{dock_id}')
        ref.set({'command': 'unlock'})
        print(f"Successfully sent 'unlock' command to {dock_id}")
        return True
    except Exception as e:
        print(f"Error sending command to Firebase: {e}")
        return False

@app.route('/start_ride', methods=['POST'])
def start_ride():
    data = request.json
    user_id = str(data.get('user_id'))
    qr_code = data.get('qr_code')

    bike_info = bike_status.get(qr_code)
    if not bike_info or bike_info.get('status') != "docked":
        return jsonify({"status": "error", "message": "Bike not available"}), 400

    dock_id = bike_info['dock_id']
    if send_unlock_command(dock_id):
        bike_info["status"] = "in_use"
        rides[user_id] = {"bike": qr_code, "status": "active"}
        return jsonify({"status": "success", "message": "Unlock command sent."})
    else:
        return jsonify({"status": "error", "message": "Failed to send unlock command."}), 500

@app.route('/end_ride', methods=['POST'])
def end_ride():
    data = request.json
    user_id = str(data.get('user_id'))

    if user_id not in rides or rides[user_id]["status"] != "active":
        return jsonify({"status": "error", "message": "No active ride found"}), 400

    bike_id = rides[user_id]["bike"]
    rides[user_id]["status"] = "completed"
    bike_status[bike_id]["status"] = "docked"
    
    dock_id = bike_status[bike_id]['dock_id']
    db.reference(f'docks/{dock_id}').set({'command': 'locked'})
    
    return jsonify({"status": "success", "message": "Ride ended successfully"})

# The __main__ block is not needed for Gunicorn, but it's fine to leave it for local testing
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)