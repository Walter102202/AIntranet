"""Role policy shared by tool discovery and execution."""

_ALL_ROLES = frozenset({'admin', 'rrhh', 'soporte', 'empleado'})
_HR = frozenset({'admin', 'rrhh'})
_SUPPORT = frozenset({'admin', 'soporte'})
_ADMIN = frozenset({'admin'})
_COLLECTIONS = frozenset({'admin', 'rrhh', 'soporte'})

POWERBI_TOOLS: frozenset[str] = frozenset({
    'list_powerbi_reports', 'analyze_powerbi_report', 'get_powerbi_report_filters',
})

# Keep insertion order: this is also the order sent to the model.
TOOL_ROLES: dict[str, frozenset[str]] = {
    'get_employees_info': _ALL_ROLES,
    'get_departments_info': _ALL_ROLES,
    'get_documents_info': _ALL_ROLES,
    'get_my_vacations': _ALL_ROLES,
    'get_my_tickets': _ALL_ROLES,
    'get_announcements': _ALL_ROLES,
    'list_powerbi_reports': _ALL_ROLES,
    'analyze_powerbi_report': _ALL_ROLES,
    'get_powerbi_report_filters': _ALL_ROLES,
    'request_vacation': _ALL_ROLES,
    'create_ticket': _ALL_ROLES,
    'get_all_vacations': _HR,
    'approve_vacation': _HR,
    'reject_vacation': _HR,
    'get_all_tickets': _SUPPORT,
    'update_ticket_status': _SUPPORT,
    'assign_ticket': _SUPPORT,
    'create_user': _ADMIN,
    'create_announcement': _ADMIN,
    'get_system_stats': _ADMIN,
    'buscar_cliente': _COLLECTIONS,
    'get_deuda_cliente': _COLLECTIONS,
    'get_atraso_promedio_ponderado': _COLLECTIONS,
    'get_facturas_cliente': _COLLECTIONS,
    'get_resumen_cliente': _COLLECTIONS,
    'get_antiguedad_saldos': _COLLECTIONS,
    'get_dashboard_cobranzas': _COLLECTIONS,
}


def can_use(role: str, tool_name: str, powerbi_enabled: bool = False) -> bool:
    return (
        tool_name in TOOL_ROLES
        and role in TOOL_ROLES[tool_name]
        and (powerbi_enabled or tool_name not in POWERBI_TOOLS)
    )


def tools_for_role(role: str, powerbi_enabled: bool) -> list[str]:
    return [name for name in TOOL_ROLES if can_use(role, name, powerbi_enabled)]
