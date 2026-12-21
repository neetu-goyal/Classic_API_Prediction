
import requests

# =====================================================
# TRAFFICSENSE AI - API CLIENT
# =====================================================

API_BASE_URL = "http://127.0.0.1:8000"

REQUEST_TIMEOUT = 30


# =====================================================
# COMMON API REQUEST HANDLER
# =====================================================

def make_api_request(endpoint, method="GET", payload=None):

    url = f"{API_BASE_URL}{endpoint}"

    try:

        if method.upper() == "GET":

            response = requests.get(
                url,
                timeout=REQUEST_TIMEOUT
            )

        elif method.upper() == "POST":

            response = requests.post(
                url,
                json=payload,
                timeout=REQUEST_TIMEOUT
            )

        else:
            return {
                "success": False,
                "error": "Unsupported HTTP method"
            }

        response.raise_for_status()

        return {
            "success": True,
            "data": response.json()
        }

    except requests.exceptions.ConnectionError:

        return {
            "success": False,
            "error": "FastAPI server is not running."
        }

    except requests.exceptions.Timeout:

        return {
            "success": False,
            "error": "API request timed out."
        }

    except requests.exceptions.HTTPError:

        try:
            error_message = response.json().get(
                "detail",
                response.text
            )
        except ValueError:
            error_message = response.text

        return {
            "success": False,
            "error": error_message
        }

    except requests.exceptions.RequestException as error:

        return {
            "success": False,
            "error": str(error)
        }

    except ValueError:

        return {
            "success": False,
            "error": "Invalid JSON response from API."
        }


# =====================================================
# TRAFFIC PREDICTION
# =====================================================

def get_traffic_prediction(junction, target_datetime):

    payload = {
        "junction": int(junction),
        "target_datetime": str(target_datetime)
    }

    return make_api_request(
        endpoint="/traffic/predict",
        method="POST",
        payload=payload
    )


# =====================================================
# DATASET OVERVIEW
# =====================================================

def get_dataset_overview():

    return make_api_request(
        endpoint="/analytics/overview"
    )


# =====================================================
# JUNCTION ANALYTICS
# =====================================================

def get_junction_analytics():

    return make_api_request(
        endpoint="/analytics/junctions"
    )


# =====================================================
# HOURLY TRAFFIC ANALYTICS
# =====================================================

def get_hourly_analytics():

    return make_api_request(
        endpoint="/analytics/hourly"
    )


# =====================================================
# API HEALTH CHECK
# =====================================================

def check_api_health():

    return make_api_request(
        endpoint="/"
    )
