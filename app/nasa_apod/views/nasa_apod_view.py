"""NASA APOD integration using the APOD Basic JSON API.
It uses the NASA's APOD Basic WordPress REST endpoint.
"""

from datetime import date, datetime
import random

import requests
from flask import render_template, request

from ...tools.logger.logger import log
from ...tools.utils.sanitize_html import sanitize_html
from app import app
from ..models.nasa_apod import NasaApod

APOD_API_URL = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
REQUEST_TIMEOUT = 20
PER_PAGE = 25  # The APOD Basic API caps this parameter at 25.
RANDOM_CANDIDATE_LIMIT = 100


@app.route('/nasa-apod', methods=['GET', 'POST'])
def nasa_apod():
    apods = []
    form_executed = None

    if request.method == 'POST' and 'nasa_apod_start_date' in request.form:
        start_date = request.form.get('nasa_apod_start_date')
        end_date = request.form.get('nasa_apod_end_date') or start_date
        apods = get_nasa_apods(start_date, end_date)
        form_executed = 'nasa_form_apod_date'

    elif request.method == 'POST' and 'nasa_apod_random_total' in request.form:
        apods_qty = request.form.get('nasa_apod_random_total')
        apods = get_nasa_apods_random(qty=apods_qty)
        form_executed = 'nasa_form_apod_random'

    return render_template(
        'nasa_apod.html',
        apods=apods,
        form_executed=form_executed
        )


def _to_legacy_date_code(value):
    """Converts YYYY-MM-DD (or a date object) to the API's YYMMDD format.
    Already-converted six-digit YYMMDD strings are also accepted.
    """
    if isinstance(value, date):
        return value.strftime('%y%m%d')

    value = str(value).strip()
    if len(value) == 6 and value.isdigit():
        return value

    return datetime.strptime(value, '%Y-%m-%d').strftime('%y%m%d')


def _request_apod_page(params):
    """Requests one APOD Basic JSON page and returns its list of records."""
    response = requests.get(
        APOD_API_URL,
        params=params,
        timeout=REQUEST_TIMEOUT)

    if not response.ok:
        raise requests.HTTPError(
            get_nasa_request_msg_error(response)
            or f"NASA APOD API returned HTTP {response.status_code}",
            response=response)

    payload = response.json()

    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ('items', 'results', 'data'):
            if isinstance(payload.get(key), list):
                return payload[key]

    raise ValueError("Unexpected response format from NASA APOD API")


def _make_apod(item, apod_id):
    """Maps APOD Basic fields onto the application's existing NasaApod model."""
    apod = NasaApod(
        id=apod_id,
        name=item.get('title', ''))

    fill_apod_fields(apod, item)
    return apod


def get_nasa_apods(start_date, end_date):
    """Gets every APOD in an inclusive date range.
    The public function signature and result tuple are retained for
    existing callers:
    ((start_date, end_date), count, apods, {'error': message}).
    """
    try:
        date_from = _to_legacy_date_code(start_date)
        date_to = _to_legacy_date_code(end_date)

        # The API expects legacy YYMMDD date codes and paginates at 25 items.
        apods_data = []
        page = 1

        while True:
            page_items = _request_apod_page({
                'date_from': date_from,
                'date_to': date_to,
                'page': page,
                'per_page': PER_PAGE,
                })
            apods_data.extend(page_items)

            if len(page_items) < PER_PAGE:
                break
            page += 1

        apods = [
            _make_apod(item, index)
            for index, item in enumerate(apods_data, start=1)
            ]

        return (start_date, end_date), len(apods), apods, {'error': ''}

    except (ValueError, requests.RequestException) as e:
        error_msg = str(e) or "Unable to retrieve APOD data."
        res = (start_date, end_date), 0, [], {'error': error_msg}
        log.info(res)
        return res
    except Exception as e:
        error_msg = f"Unable to process NASA APOD response: {e}"
        res = (start_date, end_date), 0, [], {'error': error_msg}
        log.exception(error_msg)
        return res


def get_nasa_apods_random(qty):
    """Returns a random selection from a pool of recent APOD entries.
    Note that unlike the legacy api.nasa.gov API, APOD Basic does not document a
    random/count parameter.
    To retain the application's random-results feature without scanning
    the entire archive, this fetches up to the first RANDOM_CANDIDATE_LIMIT
    recent entries (4 pages for a limit of 100) and samples from that pool.
    """
    try:
        requested_qty = int(qty)
        if requested_qty < 1:
            raise ValueError(
                "The number of random APODs must be at least 1.")

        if requested_qty > RANDOM_CANDIDATE_LIMIT:
            raise ValueError(
                f"The number of random APODs must be at most "
                f"{RANDOM_CANDIDATE_LIMIT}.")

        candidates = []
        page = 1

        while len(candidates) < RANDOM_CANDIDATE_LIMIT:
            page_items = _request_apod_page({
                'page': page,
                'per_page': PER_PAGE,
                })
            if not page_items:
                break

            candidates.extend(page_items)
            if len(page_items) < PER_PAGE:
                break
            page += 1

        selected = random.sample(
            candidates,
            k=min(requested_qty, len(candidates))
            )
        apods = [
            _make_apod(item, index)
            for index, item in enumerate(selected, start=1)
            ]

        return (qty, qty), len(apods), apods, {'error': ''}

    except (ValueError, requests.RequestException) as e:
        error_msg = str(e) or 'Unable to retrieve APOD data.'
        res = (qty, qty), 0, [], {'error': error_msg}
        log.info(res)
        return res
    except Exception as e:
        error_msg = f"Unable to process NASA APOD response: {e}"
        res = (qty, qty), 0, [], {'error': error_msg}
        log.exception(error_msg)
        return res


def fill_apod_fields(apod, item):
    """Populates the existing model from APOD Basic JSON fields."""
    apod.date = item.get('date')
    apod.title = item.get('title')
    apod.explanation = sanitize_html(item.get('explanation'))
    apod.url = item.get('url') or item.get('permalink')
    apod.url_hd = item.get('hdurl')
    apod.media_type = item.get('media_type')
    apod.copyright = sanitize_html(item.get('copyright'))

    # Current APOD Basic documentation does not list service_version
    apod.service_version = ''


def get_nasa_request_msg_error(a_request):
    """Extracts a useful error message from a failed HTTP response."""
    if a_request.ok:
        return ''

    try:
        payload = a_request.json()
    except (ValueError, requests.JSONDecodeError):
        return (getattr(a_request, 'text', '') or '').strip()

    if isinstance(payload, dict):
        if payload.get('error_message'):
            return payload['error_message']
        if payload.get('message'):
            return payload['message']
        error = payload.get('error')
        if isinstance(error, dict):
            return error.get('message', '')
        if isinstance(error, str):
            return error

    return ''
