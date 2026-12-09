"""
Herramientas y acciones disponibles para el chatbot
Define las funciones que el LLM puede llamar para ejecutar acciones
"""
import json
import secrets
from flask_babel import get_locale, gettext as _
from datetime import datetime, timedelta, date
from models import User, Employee, Department, Vacation, Document, Announcement, Ticket, Cliente, Factura, Pago, CobranzaSeguimiento, Cobranza
from config import Config
from modules.chatbot.permissions import can_use, tools_for_role
from vacation_dates import business_days


CREATE_USER_FIELDS = ('username', 'email', 'nombre_completo', 'rol')


def convert_datetime_to_str(obj):
    """
    Convierte recursivamente objetos datetime y date a strings en diccionarios y listas
    para que sean serializables a JSON

    Args:
        obj: Objeto a convertir (puede ser dict, list, datetime, date, u otro)

    Returns:
        Objeto convertido con datetime/date como strings
    """
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {key: convert_datetime_to_str(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_datetime_to_str(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_datetime_to_str(item) for item in obj)
    else:
        return obj


class ChatbotTools:
    """Gestor de herramientas del chatbot"""

    def __init__(self, user_info):
        """
        Inicializa las herramientas con información del usuario

        Args:
            user_info: Diccionario con información del usuario actual
        """
        self.user_info = user_info
        self.user_id = user_info['id']
        self.user_role = user_info['rol']

    def get_available_tools(self):
        """Return the allowed tools in OpenAI function calling format."""
        return [
            getattr(self, f'_{name}_tool')()
            for name in tools_for_role(self.user_role, Config.POWERBI_ENABLED)
        ]

    def execute_tool(self, tool_name, arguments):
        """
        Ejecuta una herramienta por su nombre

        Args:
            tool_name: Nombre de la herramienta
            arguments: Argumentos para la herramienta (dict)

        Returns:
            dict: Resultado de la ejecución
        """
        if not can_use(self.user_role, tool_name, Config.POWERBI_ENABLED):
            return {'success': False, 'error': _('You do not have permission to use this action.')}

        # Mapeo de nombres de herramientas a métodos
        tool_map = {
            'get_employees_info': self._execute_get_employees_info,
            'get_departments_info': self._execute_get_departments_info,
            'get_documents_info': self._execute_get_documents_info,
            'get_my_vacations': self._execute_get_my_vacations,
            'get_my_tickets': self._execute_get_my_tickets,
            'get_announcements': self._execute_get_announcements,
            'request_vacation': self._execute_request_vacation,
            'create_ticket': self._execute_create_ticket,
            'get_all_vacations': self._execute_get_all_vacations,
            'approve_vacation': self._execute_approve_vacation,
            'reject_vacation': self._execute_reject_vacation,
            'get_all_tickets': self._execute_get_all_tickets,
            'update_ticket_status': self._execute_update_ticket_status,
            'assign_ticket': self._execute_assign_ticket,
            'create_user': self._execute_create_user,
            'create_announcement': self._execute_create_announcement,
            'get_system_stats': self._execute_get_system_stats,
            # Cobranzas
            'buscar_cliente': self._execute_buscar_cliente,
            'get_deuda_cliente': self._execute_get_deuda_cliente,
            'get_atraso_promedio_ponderado': self._execute_get_atraso_promedio_ponderado,
            'get_facturas_cliente': self._execute_get_facturas_cliente,
            'get_resumen_cliente': self._execute_get_resumen_cliente,
            'get_antiguedad_saldos': self._execute_get_antiguedad_saldos,
            'get_dashboard_cobranzas': self._execute_get_dashboard_cobranzas,
            # PowerBI con Visión
            'list_powerbi_reports': self._execute_list_powerbi_reports,
            'analyze_powerbi_report': self._execute_analyze_powerbi_report,
            'get_powerbi_report_filters': self._execute_get_powerbi_report_filters,
        }

        if tool_name not in tool_map:
            return {'success': False, 'error': _('Tool "%(tool_name)s" not found', tool_name=tool_name)}

        try:
            result = tool_map[tool_name](arguments)
            # Convertir datetime a strings para que sea serializable a JSON
            result_serializable = convert_datetime_to_str(result)
            return {'success': True, 'data': result_serializable}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    # ========== DEFINICIONES DE HERRAMIENTAS (OpenAI Format) ==========

    def _get_employees_info_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_employees_info",
                "description": "Retrieves employee information. Search by name or list all employees.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "search_term": {
                            "type": "string",
                            "description": "Optional search term (name, job title, or email address)."
                        }
                    }
                }
            }
        }

    def _get_departments_info_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_departments_info",
                "description": "Retrieves information about company departments.",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    def _get_documents_info_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_documents_info",
                "description": "Lists available corporate documents. Optionally filter by category.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "categoria": {
                            "type": "string",
                            "description": "Document category",
                            "enum": ["politicas", "procedimientos", "manuales", "formularios", "otros"]
                        }
                    }
                }
            }
        }

    def _get_my_vacations_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_my_vacations",
                "description": "Retrieves the current user's vacation requests.",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    def _get_my_tickets_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_my_tickets",
                "description": "Retrieves support tickets created by the current user.",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    def _get_announcements_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_announcements",
                "description": "Retrieves active intranet announcements.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of announcements to return (default: 5)"
                        }
                    }
                }
            }
        }

    def _request_vacation_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "request_vacation",
                "description": "Requests vacation or leave for the current user.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "fecha_inicio": {
                            "type": "string",
                            "description": "Start date in YYYY-MM-DD format"
                        },
                        "fecha_fin": {
                            "type": "string",
                            "description": "End date in YYYY-MM-DD format"
                        },
                        "tipo": {
                            "type": "string",
                            "description": "Type of leave",
                            "enum": ["vacaciones", "permiso", "licencia_medica", "otro"]
                        },
                        "motivo": {
                            "type": "string",
                            "description": "Reason for the request"
                        }
                    },
                    "required": ["fecha_inicio", "fecha_fin", "tipo"]
                }
            }
        }

    def _create_ticket_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "create_ticket",
                "description": "Creates a support ticket.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "titulo": {
                            "type": "string",
                            "description": "Ticket title"
                        },
                        "descripcion": {
                            "type": "string",
                            "description": "Detailed description of the issue"
                        },
                        "categoria": {
                            "type": "string",
                            "description": "Ticket category",
                            "enum": ["ti", "rrhh", "mantenimiento", "administrativo", "otro"]
                        },
                        "prioridad": {
                            "type": "string",
                            "description": "Ticket priority",
                            "enum": ["baja", "media", "alta", "urgente"]
                        }
                    },
                    "required": ["titulo", "descripcion", "categoria"]
                }
            }
        }

    def _get_all_vacations_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_all_vacations",
                "description": "Retrieves all vacation requests (HR and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "estado": {
                            "type": "string",
                            "description": "Filter by status",
                            "enum": ["pendiente", "aprobada", "rechazada", "cancelada"]
                        }
                    }
                }
            }
        }

    def _approve_vacation_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "approve_vacation",
                "description": "Approves a vacation request (HR and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "vacation_id": {
                            "type": "integer",
                            "description": "Vacation request ID"
                        },
                        "comentarios": {
                            "type": "string",
                            "description": "Approver comments (optional)"
                        }
                    },
                    "required": ["vacation_id"]
                }
            }
        }

    def _reject_vacation_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "reject_vacation",
                "description": "Rejects a vacation request (HR and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "vacation_id": {
                            "type": "integer",
                            "description": "Vacation request ID"
                        },
                        "comentarios": {
                            "type": "string",
                            "description": "Reason for rejection"
                        }
                    },
                    "required": ["vacation_id", "comentarios"]
                }
            }
        }

    def _get_all_tickets_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_all_tickets",
                "description": "Retrieves all support tickets (Support and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "estado": {
                            "type": "string",
                            "description": "Filter by status",
                            "enum": ["abierto", "en_proceso", "resuelto", "cerrado"]
                        }
                    }
                }
            }
        }

    def _update_ticket_status_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "update_ticket_status",
                "description": "Updates a ticket's status (Support and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "ticket_id": {
                            "type": "integer",
                            "description": "Ticket ID"
                        },
                        "estado": {
                            "type": "string",
                            "description": "New status",
                            "enum": ["abierto", "en_proceso", "resuelto", "cerrado"]
                        }
                    },
                    "required": ["ticket_id", "estado"]
                }
            }
        }

    def _assign_ticket_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "assign_ticket",
                "description": "Assigns a ticket to a user (Support and administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "ticket_id": {
                            "type": "integer",
                            "description": "Ticket ID"
                        },
                        "assigned_to": {
                            "type": "integer",
                            "description": "Assignee's user ID"
                        }
                    },
                    "required": ["ticket_id", "assigned_to"]
                }
            }
        }

    def _create_user_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "create_user",
                "description": "Creates a user account (administrators only). Do not request or include a password; an administrator sets it in the web user edit form.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "username": {"type": "string", "description": "Username"},
                        "email": {"type": "string", "description": "Email address"},
                        "nombre_completo": {"type": "string", "description": "Full name"},
                        "rol": {
                            "type": "string",
                            "description": "User role",
                            "enum": ["admin", "empleado", "rrhh", "soporte"]
                        }
                    },
                    "required": list(CREATE_USER_FIELDS)
                }
            }
        }

    def _create_announcement_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "create_announcement",
                "description": "Creates an intranet announcement (administrators only).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "titulo": {"type": "string", "description": "Announcement title"},
                        "contenido": {"type": "string", "description": "Announcement content"},
                        "tipo": {
                            "type": "string",
                            "description": "Announcement type",
                            "enum": ["general", "urgente", "evento", "comunicado"]
                        },
                        "prioridad": {
                            "type": "string",
                            "description": "Priority",
                            "enum": ["baja", "media", "alta"]
                        }
                    },
                    "required": ["titulo", "contenido", "tipo"]
                }
            }
        }

    def _get_system_stats_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_system_stats",
                "description": "Retrieves overall system statistics (administrators only).",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    # ========== IMPLEMENTACIONES DE HERRAMIENTAS ==========

    def _execute_get_employees_info(self, args):
        """Obtiene información de empleados"""
        search_term = args.get('search_term', '')

        if search_term:
            employees = Employee.search(search_term)
        else:
            employees = Employee.get_all()

        # Manejar el caso donde employees puede ser None
        if employees is None:
            employees = []

        return {
            'total': len(employees),
            'empleados': employees[:20]  # Limitar a 20 resultados
        }

    def _execute_get_departments_info(self, args):
        """Obtiene información de departamentos"""
        departments = Department.get_all()
        # Manejar el caso donde departments puede ser None
        if departments is None:
            departments = []
        return {'departamentos': departments}

    def _execute_get_documents_info(self, args):
        """Consulta documentos"""
        categoria = args.get('categoria')

        if categoria:
            documents = Document.get_by_category(categoria)
        else:
            documents = Document.get_all()

        # Manejar el caso donde documents puede ser None
        if documents is None:
            documents = []

        return {
            'total': len(documents),
            'documentos': documents
        }

    def _execute_get_my_vacations(self, args):
        """Obtiene vacaciones del usuario actual"""
        # Obtener empleado asociado al usuario
        employee = Employee.get_by_user_id(self.user_id)
        if not employee:
            return {'error': _('You do not have a linked employee profile'), 'vacaciones': []}

        vacations = Vacation.get_by_employee(employee['id'])
        if vacations is None:
            vacations = []
        return {'vacaciones': vacations}

    def _execute_get_my_tickets(self, args):
        """Obtiene tickets del usuario actual"""
        tickets = Ticket.get_by_user(self.user_id)
        if tickets is None:
            tickets = []
        return {'tickets': tickets}

    def _execute_get_announcements(self, args):
        """Obtiene anuncios activos"""
        limit = args.get('limit', 5)
        announcements = Announcement.get_active()
        if announcements is None:
            announcements = []
        return {'anuncios': announcements[:limit]}

    def _execute_request_vacation(self, args):
        """Solicita vacaciones"""
        try:
            # Obtener empleado asociado
            employee = Employee.get_by_user_id(self.user_id)
            if not employee:
                return {
                    'success': False,
                    'error': _('You do not have a linked employee profile. Contact HR to create your profile.')
                }

            # Calcular días solicitados
            fecha_inicio = datetime.strptime(args['fecha_inicio'], '%Y-%m-%d').date()
            fecha_fin = datetime.strptime(args['fecha_fin'], '%Y-%m-%d').date()
            if fecha_fin < fecha_inicio:
                return {
                    'success': False,
                    'error': _('The end date must be after the start date')
                }

            dias = business_days(fecha_inicio, fecha_fin)
            if not dias:
                return {
                    'success': False,
                    'error': _('Choose a date range with at least one business day.')
                }

            vacation_id = Vacation.create(
                employee_id=employee['id'],
                fecha_inicio=args['fecha_inicio'],
                fecha_fin=args['fecha_fin'],
                dias=dias,
                tipo=args['tipo'],
                motivo=args.get('motivo', '')
            )

            if not vacation_id:
                return {
                    'success': False,
                    'error': _('Could not create the vacation request. Try again or contact support.')
                }

            return {
                'success': True,
                'vacation_id': vacation_id,
                'mensaje': _('✅ %(value)s request created successfully for %(dias)s days (%(value3)s to %(value4)s). Status: Pending approval.', value=args['tipo'], dias=dias, value3=args['fecha_inicio'], value4=args['fecha_fin']),
                'datos': {
                    'id': vacation_id,
                    'empleado': employee['nombre'] + ' ' + employee['apellido'],
                    'fecha_inicio': args['fecha_inicio'],
                    'fecha_fin': args['fecha_fin'],
                    'dias': dias,
                    'tipo': args['tipo'],
                    'estado': 'pendiente'
                }
            }
        except ValueError as e:
            return {
                'success': False,
                'error': _('Invalid date format. Use YYYY-MM-DD (e.g., 2026-02-23). Error: %(error)s', error=str(e))
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not create the request: %(error)s', error=str(e))
            }

    def _execute_create_ticket(self, args):
        """Crea un ticket de soporte"""
        try:
            # Validar campos requeridos
            if not args.get('titulo') or not args.get('titulo').strip():
                return {
                    'success': False,
                    'error': _('A ticket title is required and cannot be empty')
                }

            if not args.get('descripcion') or not args.get('descripcion').strip():
                return {
                    'success': False,
                    'error': _('A ticket description is required and cannot be empty')
                }

            # Crear ticket
            ticket_id = Ticket.create(
                titulo=args['titulo'],
                descripcion=args['descripcion'],
                categoria=args['categoria'],
                prioridad=args.get('prioridad', 'media'),
                solicitante_id=self.user_id
            )

            if not ticket_id:
                return {
                    'success': False,
                    'error': _('Could not create the ticket. Try again or contact support.')
                }

            return {
                'success': True,
                'ticket_id': ticket_id,
                'mensaje': _('✅ Ticket #%(ticket_id)s created successfully. Status: Open. A support team member will handle it shortly.', ticket_id=ticket_id),
                'datos': {
                    'id': ticket_id,
                    'titulo': args['titulo'],
                    'categoria': args['categoria'],
                    'prioridad': args.get('prioridad', 'media'),
                    'estado': 'abierto',
                    'solicitante': self.user_info.get('nombre_completo', 'Usuario')
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not create the ticket: %(error)s', error=str(e))
            }

    def _execute_get_all_vacations(self, args):
        """Obtiene todas las solicitudes de vacaciones (RRHH/Admin)"""
        if self.user_role not in ['admin', 'rrhh']:
            raise Exception(_('You do not have permission to perform this action'))

        vacations = Vacation.get_all()
        if vacations is None:
            vacations = []

        # Filtrar por estado si se especifica
        estado = args.get('estado')
        if estado and vacations:
            vacations = [v for v in vacations if v['estado'] == estado]

        return {'vacaciones': vacations}

    def _execute_approve_vacation(self, args):
        """Aprueba una solicitud de vacaciones (RRHH/Admin)"""
        try:
            # Verificar permisos
            if self.user_role not in ['admin', 'rrhh']:
                return {
                    'success': False,
                    'error': _('You do not have permission to approve vacation requests. This action is restricted to HR and administrators.')
                }

            # Validar vacation_id
            if not args.get('vacation_id'):
                return {
                    'success': False,
                    'error': _('A vacation request ID is required')
                }

            # Actualizar estado
            result = Vacation.update_status(
                vacation_id=args['vacation_id'],
                estado='aprobada',
                aprobador_id=self.user_id,
                comentarios=args.get('comentarios', '')
            )

            # Verificar resultado
            if not result:  # None is a database error, 0 means no row matched
                return {
                    'success': False,
                    'error': _('Could not approve the request. You can only decide pending requests from other people.')
                }

            return {
                'success': True,
                'mensaje': _('✅ Vacation request #%(value)s approved successfully.', value=args['vacation_id']),
                'datos': {
                    'vacation_id': args["vacation_id"],
                    'estado': 'aprobada',
                    'aprobador': self.user_info.get('nombre_completo', 'Usuario'),
                    'comentarios': args.get('comentarios', '')
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not approve the request: %(error)s', error=str(e))
            }

    def _execute_reject_vacation(self, args):
        """Rechaza una solicitud de vacaciones (RRHH/Admin)"""
        try:
            # Verificar permisos
            if self.user_role not in ['admin', 'rrhh']:
                return {
                    'success': False,
                    'error': _('You do not have permission to reject vacation requests. This action is restricted to HR and administrators.')
                }

            # Validar vacation_id
            if not args.get('vacation_id'):
                return {
                    'success': False,
                    'error': _('A vacation request ID is required')
                }

            # Validar comentarios (requeridos para rechazo)
            if not args.get('comentarios') or not args.get('comentarios').strip():
                return {
                    'success': False,
                    'error': _('A reason is required to reject a vacation request')
                }

            # Actualizar estado
            result = Vacation.update_status(
                vacation_id=args['vacation_id'],
                estado='rechazada',
                aprobador_id=self.user_id,
                comentarios=args['comentarios']
            )

            # Verificar resultado
            if not result:  # None is a database error, 0 means no row matched
                return {
                    'success': False,
                    'error': _('Could not reject the request. You can only decide pending requests from other people.')
                }

            return {
                'success': True,
                'mensaje': _('✅ Vacation request #%(value)s rejected.', value=args['vacation_id']),
                'datos': {
                    'vacation_id': args["vacation_id"],
                    'estado': 'rechazada',
                    'aprobador': self.user_info.get('nombre_completo', 'Usuario'),
                    'comentarios': args['comentarios']
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not reject the request: %(error)s', error=str(e))
            }

    def _execute_get_all_tickets(self, args):
        """Obtiene todos los tickets (Soporte/Admin)"""
        if self.user_role not in ['admin', 'soporte']:
            raise Exception(_('You do not have permission to view all tickets'))

        tickets = Ticket.get_all()
        if tickets is None:
            tickets = []

        # Filtrar por estado si se especifica
        estado = args.get('estado')
        if estado and tickets:
            tickets = [t for t in tickets if t['estado'] == estado]

        return {'tickets': tickets}

    def _execute_update_ticket_status(self, args):
        """Actualiza estado de un ticket (Soporte/Admin)"""
        try:
            # Verificar permisos
            if self.user_role not in ['admin', 'soporte']:
                return {
                    'success': False,
                    'error': _('You do not have permission to update tickets. This action is restricted to Support and administrators.')
                }

            # Validar ticket_id
            if not args.get('ticket_id'):
                return {
                    'success': False,
                    'error': _('A ticket ID is required')
                }

            # Validar estado
            estados_validos = ['abierto', 'en_proceso', 'resuelto', 'cerrado']
            if not args.get('estado') or args['estado'] not in estados_validos:
                return {
                    'success': False,
                    'error': _('Invalid status. Allowed statuses: %(join)s', join=', '.join(estados_validos))
                }

            # Actualizar estado
            result = Ticket.update_status(
                ticket_id=args['ticket_id'],
                estado=args['estado']
            )

            # Verificar resultado
            if not result:  # None is a database error, 0 means no row matched
                return {
                    'success': False,
                    'error': _('Could not update ticket #%(value)s. Check that the ID is correct and the ticket exists.', value=args['ticket_id'])
                }

            return {
                'success': True,
                'mensaje': _('✅ Ticket #%(value)s updated successfully.', value=args['ticket_id']),
                'datos': {
                    'ticket_id': args["ticket_id"],
                    'estado': args['estado'],
                    'actualizado_por': self.user_info.get('nombre_completo', 'Usuario')
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not update the ticket: %(error)s', error=str(e))
            }

    def _execute_assign_ticket(self, args):
        """Asigna un ticket a un usuario (Soporte/Admin)"""
        try:
            # Verificar permisos
            if self.user_role not in ['admin', 'soporte']:
                return {
                    'success': False,
                    'error': _('You do not have permission to assign tickets. This action is restricted to Support and administrators.')
                }

            # Validar ticket_id
            if not args.get('ticket_id'):
                return {
                    'success': False,
                    'error': _('A ticket ID is required')
                }

            # Validar assigned_to
            if not args.get('assigned_to'):
                return {
                    'success': False,
                    'error': _("The assignee's user ID is required")
                }

            # Verificar que el usuario asignado existe
            assigned_user = User.get_by_id(args['assigned_to'])
            if not assigned_user:
                return {
                    'success': False,
                    'error': _('No user exists with ID %(value)s', value=args['assigned_to'])
                }

            # Asignar ticket
            result = Ticket.update_status(
                ticket_id=args['ticket_id'],
                estado='en_proceso',
                asignado_a=args['assigned_to']
            )

            # Verificar resultado
            if not result:  # None is a database error, 0 means no row matched
                return {
                    'success': False,
                    'error': _('Could not assign ticket #%(value)s. Check that the ID is correct and the ticket exists.', value=args['ticket_id'])
                }

            return {
                'success': True,
                'mensaje': _('✅ Ticket #%(value)s assigned successfully to %(name)s.', value=args['ticket_id'], name=assigned_user.get('nombre_completo', 'usuario')),
                'datos': {
                    'ticket_id': args["ticket_id"],
                    'estado': 'en_proceso',
                    'asignado_a': assigned_user.get('nombre_completo', 'Usuario'),
                    'asignado_por': self.user_info.get('nombre_completo', 'Usuario')
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not assign the ticket: %(error)s', error=str(e))
            }

    def _execute_create_user(self, args):
        """Crea un nuevo usuario (Admin)"""
        try:
            import re

            # Verificar permisos
            if self.user_role != 'admin':
                return {
                    'success': False,
                    'error': _('Only administrators can create users')
                }

            # Validar campos requeridos
            for field in CREATE_USER_FIELDS:
                if not args.get(field) or not str(args[field]).strip():
                    return {
                        'success': False,
                        'error': _('The field "%(field)s" is required and cannot be empty', field=field)
                    }

            # Validar formato de email
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, args['email']):
                return {
                    'success': False,
                    'error': _('Invalid email address. Use the format user@example.com')
                }

            # Validar longitud de username
            if len(args['username']) < 3:
                return {
                    'success': False,
                    'error': _('The username must be at least 3 characters long')
                }

            # Validar rol
            roles_validos = ['admin', 'empleado', 'rrhh', 'soporte']
            if args['rol'] not in roles_validos:
                return {
                    'success': False,
                    'error': _('Invalid role. Allowed roles: %(join)s', join=', '.join(roles_validos))
                }

            # Crear usuario
            user_id = User.create(
                username=args['username'],
                password='Aa1' + secrets.token_urlsafe(32),
                email=args['email'],
                nombre_completo=args['nombre_completo'],
                rol=args['rol']
            )

            if not user_id:
                return {
                    'success': False,
                    'error': _('Could not create the user. The username or email address may already exist.')
                }

            return {
                'success': True,
                'user_id': user_id,
                'mensaje': _('Set the password in the web user edit form (Users → Edit).'),
                'datos': {
                    'id': user_id,
                    'username': args['username'],
                    'email': args['email'],
                    'nombre_completo': args['nombre_completo'],
                    'rol': args['rol']
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not create the account: %(error)s', error=str(e))
            }

    def _execute_create_announcement(self, args):
        """Crea un anuncio (Admin)"""
        try:
            # Verificar permisos
            if self.user_role != 'admin':
                return {
                    'success': False,
                    'error': _('Only administrators can create announcements')
                }

            # Validar campos requeridos
            if not args.get('titulo') or not args.get('titulo').strip():
                return {
                    'success': False,
                    'error': _('An announcement title is required and cannot be empty')
                }

            if not args.get('contenido') or not args.get('contenido').strip():
                return {
                    'success': False,
                    'error': _('Announcement content is required and cannot be empty')
                }

            # Validar tipo
            tipos_validos = ['general', 'urgente', 'evento', 'comunicado']
            if not args.get('tipo') or args['tipo'] not in tipos_validos:
                return {
                    'success': False,
                    'error': _('Invalid type. Allowed types: %(join)s', join=', '.join(tipos_validos))
                }

            # Validar prioridad (opcional)
            prioridades_validas = ['baja', 'media', 'alta']
            prioridad = args.get('prioridad', 'media')
            if prioridad not in prioridades_validas:
                return {
                    'success': False,
                    'error': _('Invalid priority. Allowed priorities: %(join)s', join=', '.join(prioridades_validas))
                }

            # Crear anuncio
            announcement_id = Announcement.create(
                titulo=args['titulo'],
                contenido=args['contenido'],
                tipo=args['tipo'],
                prioridad=prioridad,
                autor_id=self.user_id
            )

            if not announcement_id:
                return {
                    'success': False,
                    'error': _('Could not create the announcement. Try again or contact support.')
                }

            return {
                'success': True,
                'announcement_id': announcement_id,
                'mensaje': _('✅ Announcement "%(value)s" created successfully with type %(value2)s and priority %(prioridad)s.', value=args['titulo'], value2=args['tipo'], prioridad=prioridad),
                'datos': {
                    'id': announcement_id,
                    'titulo': args['titulo'],
                    'tipo': args['tipo'],
                    'prioridad': prioridad,
                    'autor': self.user_info.get('nombre_completo', 'Usuario')
                }
            }
        except Exception as e:
            return {
                'success': False,
                'error': _('Could not create the announcement: %(error)s', error=str(e))
            }

    def _execute_get_system_stats(self, args):
        """Obtiene estadísticas del sistema (Admin)"""
        if self.user_role != 'admin':
            raise Exception(_('Only administrators can view system statistics'))

        from database import execute_query

        # Obtener estadísticas
        stats = {
            'total_usuarios': execute_query("SELECT COUNT(*) as total FROM usuarios WHERE activo = TRUE", fetch=True)[0]['total'],
            'total_empleados': execute_query("SELECT COUNT(*) as total FROM empleados WHERE activo = TRUE", fetch=True)[0]['total'],
            'total_documentos': execute_query("SELECT COUNT(*) as total FROM documentos WHERE activo = TRUE", fetch=True)[0]['total'],
            'tickets_abiertos': execute_query("SELECT COUNT(*) as total FROM tickets WHERE estado IN ('abierto', 'en_proceso')", fetch=True)[0]['total'],
            'vacaciones_pendientes': execute_query("SELECT COUNT(*) as total FROM vacaciones WHERE estado = 'pendiente'", fetch=True)[0]['total'],
            'anuncios_activos': execute_query("SELECT COUNT(*) as total FROM anuncios WHERE activo = TRUE", fetch=True)[0]['total'],
        }

        return stats

    # ========== HERRAMIENTAS DE COBRANZAS ==========

    def _buscar_cliente_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "buscar_cliente",
                "description": "Finds customers by name, code, or RFC tax ID. Use this tool to find the customer ID before looking up details.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "termino_busqueda": {
                            "type": "string",
                            "description": "Customer name, code, or RFC tax ID to search for"
                        }
                    },
                    "required": ["termino_busqueda"]
                }
            }
        }

    def _get_deuda_cliente_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_deuda_cliente",
                "description": "Retrieves the total balance owed by a customer, with a breakdown by status (outstanding, overdue, etc.).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "cliente_id": {
                            "type": "integer",
                            "description": "Customer ID"
                        }
                    },
                    "required": ["cliente_id"]
                }
            }
        }

    def _get_atraso_promedio_ponderado_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_atraso_promedio_ponderado",
                "description": "Calculates the customer's average payment delay weighted by invoice amount. Useful for evaluating payment behavior.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "cliente_id": {
                            "type": "integer",
                            "description": "Customer ID"
                        }
                    },
                    "required": ["cliente_id"]
                }
            }
        }

    def _get_facturas_cliente_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_facturas_cliente",
                "description": "Retrieves a customer's invoices and their days overdue. Optionally show only outstanding and overdue invoices.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "cliente_id": {
                            "type": "integer",
                            "description": "Customer ID"
                        },
                        "solo_pendientes": {
                            "type": "boolean",
                            "description": "If true, show only outstanding and overdue invoices"
                        }
                    },
                    "required": ["cliente_id"]
                }
            }
        }

    def _get_resumen_cliente_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_resumen_cliente",
                "description": "Summarizes a customer's collections status: receivables, delays, balance aging, recent payments, and follow-ups.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "cliente_id": {
                            "type": "integer",
                            "description": "Customer ID"
                        }
                    },
                    "required": ["cliente_id"]
                }
            }
        }

    def _get_antiguedad_saldos_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_antiguedad_saldos",
                "description": "Retrieves balance aging (current, 1–30, 31–60, 61–90, and over 90 days) for one customer or all customers.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "cliente_id": {
                            "type": "integer",
                            "description": "Optional customer ID; omit to include all customers"
                        }
                    }
                }
            }
        }

    def _get_dashboard_cobranzas_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_dashboard_cobranzas",
                "description": "Retrieves collections metrics: total receivables, overdue receivables, customers with a balance, and outstanding invoices.",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        }

    # ========== IMPLEMENTACIONES DE COBRANZAS ==========

    def _execute_buscar_cliente(self, args):
        """Busca clientes por nombre, código o RFC"""
        termino = args.get('termino_busqueda', '')
        if not termino:
            return {'error': _('A search term is required'), 'clientes': []}

        clientes = Cliente.search(termino)
        if not clientes:
            return {'mensaje': _('No customers matched the search term "%(termino)s"', termino=termino), 'clientes': []}

        return {
            'total': len(clientes),
            'clientes': [{
                'id': c['id'],
                'codigo': c['codigo'],
                'razon_social': c['razon_social'],
                'rfc': c['rfc'],
                'email': c['email'],
                'telefono': c['telefono']
            } for c in clientes]
        }

    def _execute_get_deuda_cliente(self, args):
        """Obtiene la deuda total de un cliente"""
        cliente_id = args.get('cliente_id')
        if not cliente_id:
            return {'error': _('A customer ID is required')}

        cartera = Cliente.get_resumen_cartera(cliente_id)
        if not cartera:
            return {'error': _('No customer was found with ID %(cliente_id)s', cliente_id=cliente_id)}

        return {
            'cliente': {
                'id': cartera['id'],
                'codigo': cartera['codigo'],
                'razon_social': cartera['razon_social']
            },
            'deuda': {
                'saldo_total_pendiente': float(cartera['saldo_total_pendiente'] or 0),
                'saldo_vencido': float(cartera['saldo_vencido'] or 0),
                'facturas_pendientes': cartera['facturas_pendientes'] or 0,
                'facturas_vencidas': cartera['facturas_vencidas'] or 0,
                'limite_credito': float(cartera['limite_credito'] or 0),
                'credito_disponible': float((cartera['limite_credito'] or 0) - (cartera['saldo_total_pendiente'] or 0))
            }
        }

    def _execute_get_atraso_promedio_ponderado(self, args):
        """Calcula el atraso promedio ponderado de un cliente"""
        cliente_id = args.get('cliente_id')
        if not cliente_id:
            return {'error': _('A customer ID is required')}

        cliente = Cliente.get_by_id(cliente_id)
        if not cliente:
            return {'error': _('No customer was found with ID %(cliente_id)s', cliente_id=cliente_id)}

        atraso = Cliente.get_atraso_promedio_ponderado(cliente_id)

        return {
            'cliente': {
                'id': cliente['id'],
                'codigo': cliente['codigo'],
                'razon_social': cliente['razon_social']
            },
            'atraso_promedio_ponderado': {
                'dias': round(float(atraso['atraso_promedio_ponderado'] or 0), 2),
                'saldo_total_analizado': float(atraso['saldo_total'] or 0),
                'num_facturas_analizadas': atraso['num_facturas'] or 0,
                'interpretacion': self._interpretar_atraso(float(atraso['atraso_promedio_ponderado'] or 0))
            }
        }

    def _interpretar_atraso(self, dias):
        """Interpreta el atraso promedio ponderado"""
        if dias <= 0:
            return "Excelente: El cliente está al corriente en sus pagos"
        elif dias <= 15:
            return "Bueno: Atraso menor, cliente generalmente cumplido"
        elif dias <= 30:
            return "Regular: Atraso moderado, requiere seguimiento"
        elif dias <= 60:
            return "Preocupante: Atraso significativo, gestión activa requerida"
        else:
            return "Crítico: Atraso severo, considerar acciones de cobranza intensiva"

    def _execute_get_facturas_cliente(self, args):
        """Obtiene las facturas de un cliente"""
        cliente_id = args.get('cliente_id')
        if not cliente_id:
            return {'error': _('A customer ID is required')}

        cliente = Cliente.get_by_id(cliente_id)
        if not cliente:
            return {'error': _('No customer was found with ID %(cliente_id)s', cliente_id=cliente_id)}

        solo_pendientes = args.get('solo_pendientes', False)

        if solo_pendientes:
            facturas = Factura.get_pendientes_by_cliente(cliente_id)
        else:
            facturas = Factura.get_by_cliente(cliente_id)

        if not facturas:
            facturas = []

        return {
            'cliente': {
                'id': cliente['id'],
                'codigo': cliente['codigo'],
                'razon_social': cliente['razon_social']
            },
            'total_facturas': len(facturas),
            'facturas': [{
                'numero_factura': f['numero_factura'],
                'fecha_emision': f['fecha_emision'],
                'fecha_vencimiento': f['fecha_vencimiento'],
                'total': float(f['total']),
                'saldo_pendiente': float(f['saldo_pendiente']),
                'estado': f['estado'],
                'dias_vencido': f['dias_vencido'],
                'moneda': f['moneda']
            } for f in facturas]
        }

    def _execute_get_resumen_cliente(self, args):
        """Genera resumen completo de un cliente"""
        cliente_id = args.get('cliente_id')
        if not cliente_id:
            return {'error': _('A customer ID is required')}

        resumen = Cobranza.get_resumen_cliente_completo(cliente_id)
        if not resumen:
            return {'error': _('No customer was found with ID %(cliente_id)s', cliente_id=cliente_id)}

        # Formatear respuesta
        cliente = resumen['cliente']
        cartera = resumen['cartera'] or {}
        atraso = resumen['atraso_promedio_ponderado'] or {}
        antiguedad = resumen['antiguedad_saldos'] or {}

        return {
            'cliente': {
                'id': cliente['id'],
                'codigo': cliente['codigo'],
                'razon_social': cliente['razon_social'],
                'rfc': cliente['rfc'],
                'email': cliente['email'],
                'telefono': cliente['telefono'],
                'limite_credito': float(cliente['limite_credito'] or 0),
                'dias_credito': cliente['dias_credito']
            },
            'resumen_cartera': {
                'total_facturado': float(cartera.get('total_facturado') or 0),
                'saldo_pendiente': float(cartera.get('saldo_total_pendiente') or 0),
                'saldo_vencido': float(cartera.get('saldo_vencido') or 0),
                'facturas_pendientes': cartera.get('facturas_pendientes') or 0,
                'facturas_vencidas': cartera.get('facturas_vencidas') or 0
            },
            'atraso_promedio_ponderado': {
                'dias': round(float(atraso.get('atraso_promedio_ponderado') or 0), 2),
                'interpretacion': self._interpretar_atraso(float(atraso.get('atraso_promedio_ponderado') or 0))
            },
            'antiguedad_saldos': {
                'vigente': float(antiguedad.get('vigente') or 0),
                'dias_1_30': float(antiguedad.get('dias_1_30') or 0),
                'dias_31_60': float(antiguedad.get('dias_31_60') or 0),
                'dias_61_90': float(antiguedad.get('dias_61_90') or 0),
                'dias_mas_90': float(antiguedad.get('dias_mas_90') or 0)
            },
            'ultimos_pagos': [{
                'fecha': p['fecha_pago'],
                'monto': float(p['monto']),
                'metodo': p['metodo_pago'],
                'referencia': p['referencia']
            } for p in (resumen['ultimos_pagos'] or [])],
            'ultimos_seguimientos': [{
                'fecha': s['fecha_contacto'],
                'tipo': s['tipo_contacto'],
                'resultado': s['resultado'],
                'notas': s['notas']
            } for s in (resumen['ultimos_seguimientos'] or [])],
            'promesas_incumplidas': len(resumen['promesas_incumplidas'] or [])
        }

    def _execute_get_antiguedad_saldos(self, args):
        """Obtiene reporte de antigüedad de saldos"""
        cliente_id = args.get('cliente_id')

        antiguedad = Factura.get_antiguedad_saldos(cliente_id)
        if not antiguedad:
            return {'mensaje': _('There are no outstanding balances'), 'reporte': []}

        return {
            'reporte': [{
                'cliente_id': a['cliente_id'],
                'codigo': a['codigo'],
                'razon_social': a['razon_social'],
                'vigente': float(a['vigente'] or 0),
                'dias_1_30': float(a['dias_1_30'] or 0),
                'dias_31_60': float(a['dias_31_60'] or 0),
                'dias_61_90': float(a['dias_61_90'] or 0),
                'dias_mas_90': float(a['dias_mas_90'] or 0),
                'total_pendiente': float(a['total_pendiente'] or 0)
            } for a in antiguedad]
        }

    def _execute_get_dashboard_cobranzas(self, args):
        """Obtiene métricas generales de cobranzas"""
        dashboard = Cobranza.get_dashboard_cobranzas()
        if not dashboard:
            return {'error': _('Could not retrieve collections metrics')}

        return {
            'metricas': {
                'clientes_con_saldo': dashboard['total_clientes_con_saldo'] or 0,
                'facturas_pendientes': dashboard['total_facturas_pendientes'] or 0,
                'facturas_vencidas': dashboard['facturas_vencidas'] or 0,
                'cartera_total': float(dashboard['cartera_total'] or 0),
                'cartera_vencida': float(dashboard['cartera_vencida'] or 0),
                'porcentaje_vencido': round((float(dashboard['cartera_vencida'] or 0) / float(dashboard['cartera_total'] or 1)) * 100, 2)
            }
        }

    # ========== HERRAMIENTAS DE POWERBI CON VISIÓN ==========

    def _list_powerbi_reports_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "list_powerbi_reports",
                "description": "Lists available Power BI reports. Use it to discover reports before analyzing one.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "categoria": {
                            "type": "string",
                            "description": "Optional category filter",
                            "enum": ["general", "ventas", "finanzas", "operaciones", "rrhh", "marketing"]
                        }
                    }
                }
            }
        }

    def _analyze_powerbi_report_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "analyze_powerbi_report",
                "description": "Visually analyzes a Power BI report using a vision-capable model. It can describe charts, tables, KPIs, and trends or answer specific questions. Optionally apply filters before analysis. Use list_powerbi_reports first if you do not know the report ID.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "report_id": {
                            "type": "integer",
                            "description": "Power BI report ID to analyze. Use list_powerbi_reports to find available IDs."
                        },
                        "pregunta": {
                            "type": "string",
                            "description": "Optional question about the report, such as 'What is the sales trend?', 'Which month performed best?', 'Summarize the key KPIs', or 'Identify anomalies'. Omit it for a full overview."
                        },
                        "filtros": {
                            "type": "object",
                            "description": "Optional filters to apply before analysis. Simple format: {\"Field\": \"Value\"}, e.g. {\"Month\": \"March\", \"Region\": \"North\"}. Full format: {\"Filter\": {\"table\": \"Table\", \"column\": \"Column\", \"value\": \"Value\", \"operator\": \"eq\"}}. Operators: eq (equal), ne (not equal), gt (greater than), lt (less than), ge (at least), le (at most), in (list membership).",
                            "additionalProperties": True
                        }
                    },
                    "required": ["report_id"]
                }
            }
        }

    def _get_powerbi_report_filters_tool(self):
        return {
            "type": "function",
            "function": {
                "name": "get_powerbi_report_filters",
                "description": "Retrieves the available filters for a Power BI report before analysis, including filter names, tables, columns, and available values.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "report_id": {
                            "type": "integer",
                            "description": "Power BI report ID. Use list_powerbi_reports to find available IDs."
                        }
                    },
                    "required": ["report_id"]
                }
            }
        }

    # ========== IMPLEMENTACIONES DE POWERBI ==========

    def _execute_list_powerbi_reports(self, args):
        """Lista reportes de PowerBI disponibles"""
        try:
            from models import PowerBIReport

            categoria = args.get('categoria')
            reports = PowerBIReport.get_all()

            if not reports:
                return {'mensaje': _('There are no Power BI reports available.'), 'reportes': []}

            # Filtrar por categoría si se especifica
            if categoria:
                reports = [r for r in reports if r.get('categoria') == categoria]
                if not reports:
                    return {'mensaje': _('There are no reports in the "%(categoria)s" category.', categoria=categoria), 'reportes': []}

            # Filtrar solo activos
            reports_activos = [r for r in reports if r.get('activo', True)]

            if not reports_activos:
                return {'mensaje': _('There are no active reports at the moment.'), 'reportes': []}

            return {
                'total': len(reports_activos),
                'reportes': [{
                    'id': r['id'],
                    'titulo': r['titulo'],
                    'descripcion': r.get('descripcion', 'Sin descripción'),
                    'categoria': r.get('categoria', 'general')
                } for r in reports_activos]
            }

        except Exception as e:
            return {
                'success': False,
                'error': _('Could not list Power BI reports: %(error)s', error=str(e))
            }

    def _execute_analyze_powerbi_report(self, args):
        """Analiza un reporte de PowerBI usando visión (GPT-5.1) con soporte para filtros"""
        try:
            from models import PowerBIReport
            from modules.chatbot.screenshot_service import ScreenshotService
            from modules.chatbot.llm_client import LLMClient
            import logging
            import json

            logger = logging.getLogger(__name__)

            report_id = args.get('report_id')
            pregunta = args.get('pregunta', '')
            filtros = args.get('filtros', None)

            # Validar report_id
            if not report_id:
                return {
                    'success': False,
                    'error': _('A report ID is required. Use list_powerbi_reports to see the available reports.')
                }

            # Obtener reporte
            logger.info(f"Obteniendo reporte Power BI ID: {report_id}")
            report = PowerBIReport.get_by_id(report_id)

            if not report:
                return {
                    'success': False,
                    'error': _('No report was found with ID %(report_id)s. Use list_powerbi_reports to see the available reports.', report_id=report_id)
                }

            # Verificar que esté activo
            if not report.get('activo', True):
                return {
                    'success': False,
                    'error': _('The report "%(value)s" is currently inactive.', value=report['titulo'])
                }

            # Procesar filtros si se proporcionan
            filters_dict = None
            if filtros:
                if isinstance(filtros, str):
                    try:
                        filters_dict = json.loads(filtros)
                    except:
                        filters_dict = {'filtro': filtros}
                elif isinstance(filtros, dict):
                    filters_dict = filtros

                logger.info(f"Filtros a aplicar: {filters_dict}")

            logger.info(f"Capturando screenshot del reporte: {report['titulo']}")

            # Capturar screenshot del reporte Power BI con filtros
            screenshot_base64 = ScreenshotService.capture_powerbi_report(
                embed_url=report['embed_url'],
                width=1920,
                height=1080,
                wait_time=8000,  # 8 segundos para que cargue PowerBI completamente
                filters=filters_dict  # Pasar filtros
            )

            logger.info(f"Screenshot capturado exitosamente ({len(screenshot_base64)} caracteres)")

            # Construir información de filtros para el prompt
            filtros_info = ""
            if filters_dict:
                filtros_lista = []
                for key, value in filters_dict.items():
                    if isinstance(value, dict):
                        filtros_lista.append(f"{key} = {value.get('value', value)}")
                    else:
                        filtros_lista.append(f"{key} = {value}")
                filtros_info = f"\n🔍 **Applied filters:** {', '.join(filtros_lista)}\n"

            # Construir mensaje para el LLM con contexto del reporte
            interface_language = "Spanish" if str(get_locale()) == "es" else "English"
            vision_prompt = f"""You are analyzing the Power BI report "{report['titulo']}".
Reply in the language the user writes in. If unclear, use {interface_language}.

REPORT INFORMATION:
- Title: {report['titulo']}
- Description: {report.get('descripcion', 'Not available')}
- Category: {report.get('categoria', 'general')}{filtros_info}
"""
            if pregunta:
                vision_prompt += f"""
User question: {pregunta}

Answer clearly and in detail using what is visible in the charts, tables, and KPIs."""
            else:
                vision_prompt += """
Provide a detailed analysis of the report:
1. Overview of what the report shows.
2. The visible charts and visualizations, including types, data, and approximate values.
3. Key KPIs and other important metrics.
4. Visible trends and patterns.
5. Notable findings or anomalies.
6. A summary of any important data shown in tables.

Use specific visible numbers and percentages. Organize the analysis clearly and professionally."""

            logger.info("Enviando imagen a GPT-5.1 para análisis con visión...")

            # Llamar al LLM con visión (GPT-5.1 optimizado)
            llm = LLMClient()
            response = llm.chat_completion_with_vision(
                messages=[{'role': 'user', 'content': vision_prompt}],
                image_base64=screenshot_base64
            )

            # Extraer respuesta del análisis
            content, _tool_calls = llm.extract_response(response)

            logger.info("Análisis de visión completado exitosamente")

            return {
                'success': True,
                'report': {
                    'id': report['id'],
                    'titulo': report['titulo'],
                    'descripcion': report.get('descripcion'),
                    'categoria': report.get('categoria')
                },
                'analisis': content,
                'filtros_aplicados': filters_dict if filters_dict else None,
                'metadata': {
                    'pregunta_usuario': pregunta if pregunta else 'Análisis general',
                    'modelo_usado': llm.model,
                    'con_filtros': bool(filters_dict)
                }
            }

        except Exception as e:
            logger.error(f"Error al analizar reporte Power BI: {str(e)}", exc_info=True)
            return {
                'success': False,
                'error': _('Could not analyze the report: %(error)s', error=str(e))
            }

    def _execute_get_powerbi_report_filters(self, args):
        """Obtiene los filtros disponibles para un reporte de PowerBI"""
        try:
            from models import PowerBIReport
            from modules.chatbot.screenshot_service import ScreenshotService
            import logging

            logger = logging.getLogger(__name__)

            report_id = args.get('report_id')

            # Validar report_id
            if not report_id:
                return {
                    'success': False,
                    'error': _('A report ID is required. Use list_powerbi_reports to see the available reports.')
                }

            # Obtener reporte
            logger.info(f"Obteniendo filtros del reporte Power BI ID: {report_id}")
            report = PowerBIReport.get_by_id(report_id)

            if not report:
                return {
                    'success': False,
                    'error': _('No report was found with ID %(report_id)s.', report_id=report_id)
                }

            # Obtener filtros disponibles del reporte
            available_filters = report.get('available_filters')

            if not available_filters:
                return {
                    'success': True,
                    'report': {
                        'id': report['id'],
                        'titulo': report['titulo']
                    },
                    'filtros': {},
                    'mensaje': _('This report has no configured filters. You can try using generic filters based on the fields in the report.')
                }

            # Parsear filtros desde metadatos
            parsed_filters = ScreenshotService.parse_filters_from_metadata(available_filters)

            return {
                'success': True,
                'report': {
                    'id': report['id'],
                    'titulo': report['titulo'],
                    'descripcion': report.get('descripcion')
                },
                'filtros': parsed_filters,
                'total_filtros': len(parsed_filters),
                'mensaje': _('Found %(len)s filters available for this report.', len=len(parsed_filters))
            }

        except Exception as e:
            logger.error(f"Error al obtener filtros del reporte: {str(e)}", exc_info=True)
            return {
                'success': False,
                'error': _('Could not retrieve filters: %(error)s', error=str(e))
            }
