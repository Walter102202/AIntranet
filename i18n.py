"""Request locale and shared UI translations."""

import logging
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from flask import Blueprint, abort, redirect, request, session
from flask_babel import Babel, get_locale, lazy_gettext as _


SUPPORTED_LOCALES = ('en', 'es')

LABELS: dict[str, str] = {
    'admin': _('Admin'),
    'rrhh': _('HR'),
    'soporte': _('Support'),
    'empleado': _('Employee'),
    'vacaciones': _('Vacation'),
    'permiso': _('Personal Leave'),
    'licencia_medica': _('Medical Leave'),
    'otro': _('Other'),
    'pendiente': _('Pending'),
    'aprobada': _('Approved'),
    'rechazada': _('Rejected'),
    'cancelada': _('Cancelled'),
    'abierto': _('Open'),
    'en_proceso': _('In Progress'),
    'resuelto': _('Resolved'),
    'cerrado': _('Closed'),
    'baja': _('Low'),
    'media': _('Medium'),
    'alta': _('High'),
    'urgente': _('Urgent'),
    'ti': _('Information Technology (IT)'),
    'mantenimiento': _('Maintenance'),
    'administrativo': _('Administrative'),
    'general': _('General'),
    'evento': _('Event'),
    'comunicado': _('Notice'),
    'politicas': _('Policies'),
    'procedimientos': _('Procedures'),
    'manuales': _('Manuals'),
    'formularios': _('Forms'),
    'otros': _('Other Documents'),
    'ventas': _('Sales'),
    'finanzas': _('Finance'),
    'operaciones': _('Operations'),
    'marketing': _('Marketing'),
    'parcial': _('Partial'),
    'pagada': _('Paid'),
    'vencida': _('Overdue'),
    'llamada': _('Call'),
    'email': _('Email'),
    'visita': _('Visit'),
    'whatsapp': _('WhatsApp'),
    'carta': _('Letter'),
    'contactado': _('Contacted'),
    'no_contesta': _('No Answer'),
    'promesa_pago': _('Promise to Pay'),
    'rechaza_pago': _('Payment Refused'),
    'pago_realizado': _('Payment Made'),
}

JS_STRINGS: dict[str, str] = {
    'openAssistant': _('Open virtual assistant'),
    'assistant': _('Virtual Assistant'),
    'sessionSummary': _('View session summary'),
    'clearHistory': _('Clear history'),
    'newConversation': _('New conversation'),
    'close': _('Close'),
    'send': _('Send'),
    'writeMessage': _('Write your message...'),
    'welcomeAssistant': _("Hi! I'm your virtual assistant"),
    'assistantHelp': _('I can help with information and actions in the intranet.'),
    'documentsSuggestion': _('How many documents are available?'),
    'vacationQuestion': _('What vacation requests do I have pending?'),
    'vacationSuggestion': _('View my vacation requests'),
    'ticketQuestion': _('I want to create a support ticket'),
    'ticketSuggestion': _('Create support ticket'),
    'chatError': _('Sorry, an error occurred: {error}'),
    'chatUnavailable': _("Sorry, I can't connect to the server right now. Please try again later."),
    'confirmAction': _('Confirm'),
    'cancelAction': _('Cancel'),
    'actionHandled': _('This action was already handled.'),
    'actionExpired': _('This action expired. Ask again.'),
    'newConversationConfirm': _('Start a new conversation? Your current history will be lost.'),
    'newConversationError': _('Could not start a new conversation'),
    'unknown': _('Unknown'),
    'sessionTitle': _('Session Summary'),
    'sessionStarted': _('Started:'),
    'lastMessage': _('Last message:'),
    'statistics': _('Statistics:'),
    'totalMessages': _('Total messages:'),
    'userMessages': _('User messages:'),
    'assistantMessages': _('Assistant replies:'),
    'estimatedTokens': _('Estimated tokens:'),
    'executedActions': _('Actions performed:'),
    'actionCount': _('{count} times ({successful} successful)'),
    'none': _('None'),
    'noSessionSummary': _('There is no active session, or the summary could not be retrieved.'),
    'sessionSummaryError': _('Could not retrieve the session summary.'),
    'clearHistoryConfirm': _('Clear all conversation history? This cannot be undone.'),
    'historyCleared': _('✅ History cleared successfully. Starting a new conversation.'),
    'clearHistoryDetail': _('Could not clear history: {error}'),
    'clearHistoryError': _('Could not clear the history.'),
    'deleteConfirm': _('Are you sure you want to delete this item?'),
    'noFile': _('No file selected'),
    'passwordGenerated': _('Generated password: {password}\n\nMake sure to save it or send it to the user.'),
    'passwordMismatch': _('The passwords do not match'),
    'deactivateUserConfirm': _('Are you sure you want to deactivate this user?'),
    'activateUserConfirm': _('Are you sure you want to activate this user?'),
    'deleteReportConfirm': _('Are you sure you want to delete this report?'),
    'reportTitleRequired': _('Please enter a report title'),
    'invalidPowerBICode': _('Please paste valid Power BI code'),
    'invalidPowerBIUrl': _('The Power BI URL is invalid'),
    'powerBILoadError': _('Could not load the Power BI report'),
    'powerBICheckUrl': _('Check the embed URL or contact the administrator'),
    'fullscreenError': _('Could not enter full screen. Error: {error}'),
    'reportSlow': _('The report is taking longer than expected'),
    'reportSlowHelp': _('If it does not load in a few seconds, check the Power BI URL'),
    'selectCustomer': _('Please select a customer'),
    'loadResultsError': _('Could not load results'),
    'loadResultsDetail': _('Could not load the results: {error}'),
    'model': _('Model'),
    'classification': _('Classification'),
    'score': _('Score'),
    'paymentProbabilityShort': _('Payment Prob.'),
    'daysToPay': _('Days to Pay'),
    'confidence': _('Confidence'),
    'priority': _('Priority'),
    'lastRun': _('Last run:'),
    'predictionScore': _('Prediction Score'),
    'paymentProbability': _('Payment Probability'),
    'estimatedDaysToPay': _('Estimated Days to Pay'),
    'days': _('days'),
    'recoverableAmount': _('Recoverable Amount'),
    'segment': _('Segment'),
    'recommendations': _('Recommendations'),
    'action': _('Action:'),
    'priorityLabel': _('Priority:'),
    'modelExplanation': _('Model Explanation'),
    'topFactors': _('Top Factors'),
    'viewKdd': _('View KDD Process'),
    'noKdd': _('No KDD process information is available'),
    'kddError': _('Could not load the KDD process'),
    'kddSelection': _('Selection'),
    'kddSelectionDescription': _('Selecting relevant data'),
    'kddPreprocessing': _('Preprocessing'),
    'kddPreprocessingDescription': _('Cleaning and preparing data'),
    'kddTransformation': _('Transformation'),
    'kddTransformationDescription': _('Transforming variables'),
    'kddMining': _('Data Mining'),
    'kddMiningDescription': _('Running the ML algorithm'),
    'kddInterpretation': _('Interpretation'),
    'kddInterpretationDescription': _('Evaluating and interpreting results'),
    'noData': _('No data'),
    'descriptionLabel': _('Description:'),
    'duration': _('Duration:'),
    'seconds': _('seconds'),
    'details': _('Details:'),
    'noKddStage': _('No information is available for this stage'),
    'highRisk': _('High Risk'),
    'mediumRisk': _('Medium Risk'),
    'lowRisk': _('Low Risk'),
    'high': _('High'),
    'medium': _('Medium'),
    'low': _('Low'),
    'completed': _('Completed'),
    'pending': _('Pending'),
    'inProgress': _('In Progress'),
    'failed': _('Failed'),
    'skipped': _('Skipped'),
    'regressionModel': _('Regression'),
    'clusteringModel': _('Clustering'),
    'predictionModel': _('Prediction'),
}

i18n_bp = Blueprint('i18n', __name__)


def select_locale() -> str:
    preferred = session.get('lang')
    if preferred in SUPPORTED_LOCALES:
        return preferred
    accepted = request.accept_languages
    # Offer regional variants of supported languages so a preferred es-CL
    # is not outranked by a lower-quality exact match for en.
    variants = tuple(
        code.lower().replace('_', '-') for code, _quality in accepted
        if code.lower().replace('_', '-').partition('-')[0] in SUPPORTED_LOCALES
        and ('-' in code or '_' in code)
    )
    match = accepted.best_match(SUPPORTED_LOCALES + variants)
    return match.partition('-')[0] if match else 'en'


@i18n_bp.get('/lang/<code>')
def set_language(code):
    if code not in SUPPORTED_LOCALES:
        abort(404)

    session['lang'] = code
    try:
        referrer = urlsplit(request.referrer or '')
    except ValueError:
        return redirect('/')

    path = referrer.path or '/'
    if (
        referrer.scheme in ('http', 'https')
        and referrer.netloc.lower() == request.host.lower()
        and path.startswith('/')
        and not path.startswith('//')
        and '\\' not in path
    ):
        return redirect(urlunsplit(('', '', path, referrer.query, '')))
    return redirect('/')


def label(value: str | None) -> str:
    if value is None:
        return ''
    return str(LABELS.get(value, value))


def compile_catalogs(translations_dir: Path) -> None:
    """Compile each messages.po whose messages.mo is missing or older (the .mo files are git-ignored)."""
    from babel.messages.mofile import write_mo
    from babel.messages.pofile import read_po

    for po_path in Path(translations_dir).glob('*/LC_MESSAGES/messages.po'):
        mo_path = po_path.with_suffix('.mo')
        if mo_path.exists() and mo_path.stat().st_mtime >= po_path.stat().st_mtime:
            continue
        with po_path.open('rb') as po_file:
            catalog = read_po(po_file, locale=po_path.parent.parent.name)
        with mo_path.open('wb') as mo_file:
            write_mo(mo_file, catalog)


def init_i18n(app) -> None:
    # Without this, a run outside Docker that skipped `pybabel compile` would
    # silently show English after switching to Spanish.
    try:
        compile_catalogs(Path(app.root_path) / 'translations')
    except OSError:
        logging.getLogger(__name__).warning('Could not compile translations', exc_info=True)
    Babel(app, locale_selector=select_locale)
    app.add_template_filter(label)
    app.register_blueprint(i18n_bp)

    @app.context_processor
    def translated_ui():
        return {
            'current_locale': str(get_locale()),
            'js_strings': {key: str(message) for key, message in JS_STRINGS.items()},
        }
