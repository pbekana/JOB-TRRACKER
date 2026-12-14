(function () {
    'use strict';

    var LANG_STORAGE_KEY = 'jt_lang';
    var LEGACY_LANG_KEY = 'language';
    var TZ_STORAGE_KEY = 'jt_timezone';

    var DICT = {
        en: {
            nav: {
                brand: 'JobTracker',
                dashboard: 'Dashboard',
                applications: 'Applications',
                companies: 'Companies',
                timeline: 'Timeline',
                settings: 'Settings',
                contacts: 'Contacts',
                resources: 'Resources',
                login: 'Login',
                home: 'Home',
                about: 'About',
                menuAria: 'Toggle navigation menu',
                notificationsAria: 'Notifications',
                accountAria: 'Account menu'
            },
            common: {
                loading: 'Loading...',
                save: 'Save',
                cancel: 'Cancel',
                confirm: 'Confirm',
                ok: 'OK',
                edit: 'Edit',
                update: 'Update',
                delete: 'Delete',
                search: 'Search',
                reset: 'Reset',
                close: 'Close',
                logout: 'Logout',
                editProfile: 'Edit Profile',
                profileRole: 'Job Seeker',
                signedInAs: 'Signed in as:',
                previous: 'Previous',
                next: 'Next',
                noResults: 'No matching results found.'
            },
            status: {
                APPLIED: 'Applied',
                PHONE_SCREEN: 'Phone Screen',
                INTERVIEWING: 'Interviewing',
                OFFER: 'Offer',
                REJECTED: 'Rejected',
                HIRED: 'Hired'
            },
            dashboard: {
                pageTitle: 'Dashboard — JobTracker',
                title: 'Dashboard',
                welcomeBack: 'Welcome back, {email}',
                welcomeGuest: 'Welcome back',
                totalApplications: 'Total Applications',
                applicationStages: 'Application Stages',
                applied: 'Applied',
                interviewing: 'Interviewing',
                offer: 'Offer',
                rejected: 'Rejected',
                recentActivity: 'Recent Activity',
                applicationsThisWeek: 'Applications This Week',
                addApplication: 'Add Application',
                viewAllApplications: 'View All Applications',
                days: {
                    mon: 'Mon',
                    tue: 'Tue',
                    wed: 'Wed',
                    thu: 'Thu',
                    fri: 'Fri',
                    sat: 'Sat',
                    sun: 'Sun'
                }
            },
            apps: {
                pageTitle: 'Applications — JobTracker',
                addNewHeading: 'Add New Application',
                editingHeading: 'Edit Application #{id}',
                companyLabel: 'Company Name',
                companyPlaceholder: 'Enter company name',
                jobTitleLabel: 'Job Title',
                jobTitlePlaceholder: 'Enter job title',
                descriptionLabel: 'Job Description',
                descriptionPlaceholder: 'Optional job description',
                resumeLabel: 'Resume',
                coverLetterLabel: 'Cover Letter',
                currentFile: 'Current file: {name}',
                appLinkLabel: 'Application Link',
                appLinkPlaceholder: 'https://...',
                statusLabel: 'Status',
                interviewDateLabel: 'Interview Date',
                interviewTimeLabel: 'Interview Time',
                notesLabel: 'Notes',
                notesPlaceholder: 'Optional notes',
                createKanbanLabel: 'Also create a linked Kanban card',
                saveBtn: 'Save Application',
                updateBtn: 'Update Application',
                savingBtn: 'Saving...',
                cancelEditBtn: 'Cancel Edit',
                viewBtn: 'Refresh List',
                savedHeading: 'Saved Applications',
                keywordPlaceholder: 'Keyword search...',
                companyFilterPlaceholder: 'Company...',
                allStatuses: 'All Statuses',
                sortNewest: 'Newest First',
                sortOldest: 'Oldest First',
                sortCompany: 'Company (A-Z)',
                sortInterviewDate: 'Interview Date',
                sortStatus: 'Status',
                perPage5: '5 / page',
                perPage10: '10 / page',
                perPage20: '20 / page',
                tableCompany: 'Company',
                tableTitle: 'Job Title',
                tableDescription: 'Description',
                tableFiles: 'Files',
                tableLink: 'Link',
                tableStatus: 'Status',
                tableInterview: 'Interview Schedule',
                tableNotes: 'Notes',
                tableKanban: 'Kanban',
                tableActions: 'Actions',
                resumeLink: 'Resume',
                coverLink: 'Cover',
                openLink: 'Open',
                loadingApps: 'Loading applications...',
                emptyApps: 'No matching applications found.',
                pageInfo: 'Page {page} of {totalPages} ({total} total)',
                validationRequired: 'Please enter at least Company Name and Job Title.',
                editingStatus: 'Editing application #{id}',
                editCancelled: 'Edit cancelled.',
                appSaved: 'Application saved!',
                appUpdated: 'Application updated!',
                toastSaved: 'Saved: {jobTitle} at {company}',
                toastUpdated: 'Updated: {jobTitle} at {company}',
                deleteConfirm: 'Delete application "{jobTitle}" at "{company}"? Any linked Kanban card will also be removed.',
                deletedToast: 'Application deleted.',
                activityTitle: 'Application Activity Timeline',
                viewInTimeline: 'Open full Timeline',
                noTimelineYet: 'No recorded activities yet.'
            },
            companies: {
                pageTitle: 'Kanban Board — JobTracker',
                boardTitle: 'My Application Board',
                addJob: '+ Add Job',
                addedOn: 'Added on {date}',
                notesPrefix: 'Notes: {notes}',
                noNotes: 'No notes yet',
                linkedApp: 'Linked Application #{id}',
                deleteConfirm: 'Delete this Kanban card? (Linked application records are kept.)',
                deletedToast: 'Kanban card deleted.',
                addedToast: 'Kanban card added.',
                updatedToast: 'Kanban card updated.',
                standaloneOption: '-- Standalone card (unlinked) --',
                addTitleLabel: 'Job Title (optional if linked)',
                addTitlePlaceholder: 'e.g. Software Engineer',
                addNotesLabel: 'Notes',
                addNotesPlaceholder: 'Optional notes',
                linkAppLabel: 'Link Existing Application',
                provideTitleOrApp: 'Provide a title or select an application to link.',
                editModalTitle: 'Update Kanban Card',
                fieldTitle: 'Card Title',
                fieldDate: 'Date',
                fieldStatus: 'Column / Stage',
                fieldNotes: 'Notes',
                fieldImageUrl: 'Image URL or uploaded path',
                fieldUploadImage: 'Upload image from device (PNG, JPG, GIF, WebP)',
                imagePreview: 'Image Preview',
                replaceImage: 'Choose Image File',
                removeImage: 'Remove Image',
                saveChanges: 'Save Changes',
                savingChanges: 'Saving...',
                uploadingImage: 'Uploading image...',
                titleRequired: 'Card title is required.',
                invalidImageType: 'Image extension ".{ext}" is not allowed.',
                imageTooLarge: 'Image exceeds max limit of {maxMb} MB.',
                imageEmpty: 'Selected image file is empty.'
            },
            timeline: {
                pageTitle: 'Timeline — JobTracker',
                heading: 'Timeline',
                subtitle: 'View all activities and updates related to your job applications.',
                searchPlaceholder: 'Search by company, job title, or date',
                exportPdf: 'Export PDF',
                exportingPdf: 'Exporting PDF...',
                exportSuccess: 'Timeline PDF exported.',
                exportFailed: 'Failed to export PDF: {error}',
                loading: 'Loading your application timeline...',
                empty: 'No application timeline activities found yet. Create an application to track its milestones automatically.',
                emptySearch: 'No timeline activities matched your search.',
                noInterview: 'No interview scheduled',
                interviewLabel: 'Interview: {date}',
                markInterviewCompleted: '+ Interview Completed',
                markOfferAccepted: '+ Offer Accepted',
                milestoneRecorded: 'Timeline milestone recorded.',
                events: {
                    APPLICATION_SUBMITTED: 'Application Submitted',
                    INTERVIEW_SCHEDULED: 'Interview Scheduled',
                    INTERVIEW_COMPLETED: 'Interview Completed',
                    OFFER_RECEIVED: 'Offer Received',
                    OFFER_ACCEPTED: 'Offer Accepted',
                    APPLICATION_REJECTED: 'Application Rejected'
                }
            },
            settings: {
                pageTitle: 'Settings — JobTracker',
                heading: 'Settings',
                appearance: 'Appearance',
                darkMode: 'Dark Mode',
                darkModeDesc: 'Switch to a darker colour theme',
                languageSection: 'Language & Region',
                displayLanguage: 'Display Language',
                displayLanguageDesc: 'Choose the language used across the app',
                langEn: 'English',
                langEs: 'Spanish (Español)',
                timezoneLabel: 'Timezone',
                timezoneDesc: 'Used for interview reminders and activity dates',
                useBrowserTz: 'Use Browser Timezone',
                notifications: 'Notifications',
                emailNotif: 'Email Notifications',
                emailNotifDesc: 'Receive updates about your applications by email',
                privacy: 'Privacy',
                profileVisibility: 'Profile Visibility',
                profileVisibilityDesc: 'Control who can see your profile',
                visPublic: 'Public',
                visPrivate: 'Private',
                saveSettings: 'Save Settings',
                savingSettings: 'Saving...',
                savedToast: 'Settings saved successfully.',
                saveFailed: 'Could not save settings: {error}'
            },
            login: {
                pageTitle: 'Account & Login — JobTracker',
                manageAccount: 'Manage Your Account',
                signUp: 'Sign Up',
                login: 'Log In',
                emailLabel: 'Email:',
                emailPlaceholder: 'Enter your email',
                passwordLabel: 'Password (min 8 characters):',
                passwordPlaceholder: 'Enter your password',
                registerBtn: 'Register',
                loginBtn: 'Login',
                dashboardBtn: 'Dashboard',
                cloudSync: 'Cloud Sync',
                cloudSyncDesc: 'Sync your application data with the cloud for seamless access across devices.',
                exportCsv: 'Export as CSV',
                exportCsvDesc: 'Export your job applications to a CSV file for offline analysis.',
                exportBtn: 'Export',
                exportPdf: 'Export as PDF',
                exportPdfDesc: 'Generate a PDF report of your application timeline for sharing or archiving.',
                security: 'Security',
                changePassword: 'Change Password',
                changePasswordDesc: 'Change your password to maintain account security.',
                changeBtn: 'Change',
                deleteAccount: 'Delete Account',
                deleteAccountDesc: 'Delete your account and all associated data permanently.',
                deleteBtn: 'Delete',
                signInPrompt: 'Please sign in first.',
                accountCreated: 'Account created and signed in.',
                loginSuccess: 'Login successful.',
                googleSuccess: 'Google sign-in successful.',
                passwordUpdated: 'Password updated!',
                accountDeleted: 'Account deleted.',
                deleteAccountConfirm: 'Are you sure you want to delete your account and all associated applications? This cannot be undone.'
            },
            notifications: {
                title: 'Notifications',
                markAllRead: 'Mark all read',
                markRead: 'Mark read',
                viewJob: 'View details',
                newJobBadge: 'New Job',
                reminderBadge: 'Reminder',
                startingNowBadge: 'Starting Now',
                newJobAdded: 'New job added: {title} at {company}',
                addedOn: 'Added {date}',
                scheduledFor: 'Scheduled: {dateTime}',
                remaining24h: 'In ~{hours}h',
                remainingMins: 'In {mins} min',
                remainingNow: 'Starting now',
                remainingPast: 'Scheduled time passed',
                empty: 'No notifications yet.',
                allMarkedRead: 'All notifications marked as read.',
                toastNewJob: 'New job added: {title} at {company}',
                toastReminder: 'Upcoming interview: {title} at {company} ({timing})'
            },
            contacts: {
                pageTitle: 'Contacts — JobTracker',
                heading: 'Contacts',
                role: 'Software Developer',
                email: 'Email',
                phone: 'Phone',
                linkedin: 'LinkedIn',
                github: 'GitHub'
            },
            resources: {
                pageTitle: 'Resources — JobTracker',
                heading: 'Resources',
                subheading: 'Useful links and tools for your job search',
                linkedinTitle: 'LinkedIn',
                linkedinDesc: 'Connect with professionals and explore job opportunities on LinkedIn.',
                linkedinLink: 'Visit LinkedIn',
                githubTitle: 'GitHub',
                githubDesc: 'Browse open-source projects and explore repositories on GitHub.',
                githubLink: 'Visit GitHub',
                blogTitle: 'Medium Blog',
                blogDesc: 'Read articles on software engineering, career tips, and technology trends.',
                blogLink: 'Read Blog'
            },
            about: {
                pageTitle: 'About — JobTracker',
                heading: 'About JobTracker',
                p1: 'JobTracker helps job seekers organize applications, interviews, timelines, and reminders in one workspace.',
                p2: 'Built to keep your job search focused, transparent, and easy to manage.'
            },
            home: {
                pageTitle: 'Home — JobTracker',
                heading: 'Welcome to JobTracker',
                getStarted: 'Get Started'
            }
        },
        es: {
            nav: {
                brand: 'JobTracker',
                dashboard: 'Panel',
                applications: 'Postulaciones',
                companies: 'Empresas',
                timeline: 'Línea de Tiempo',
                settings: 'Configuración',
                contacts: 'Contactos',
                resources: 'Recursos',
                login: 'Acceso',
                home: 'Inicio',
                about: 'Acerca de',
                menuAria: 'Alternar menú de navegación',
                notificationsAria: 'Notificaciones',
                accountAria: 'Menú de cuenta'
            },
            common: {
                loading: 'Cargando...',
                save: 'Guardar',
                cancel: 'Cancelar',
                confirm: 'Confirmar',
                ok: 'Aceptar',
                edit: 'Editar',
                update: 'Actualizar',
                delete: 'Eliminar',
                search: 'Buscar',
                reset: 'Restablecer',
                close: 'Cerrar',
                logout: 'Cerrar sesión',
                editProfile: 'Editar perfil',
                profileRole: 'Candidato',
                signedInAs: 'Sesión iniciada como:',
                previous: 'Anterior',
                next: 'Siguiente',
                noResults: 'No se encontraron resultados.'
            },
            status: {
                APPLIED: 'Postulado',
                PHONE_SCREEN: 'Filtro telefónico',
                INTERVIEWING: 'En entrevista',
                OFFER: 'Oferta',
                REJECTED: 'Rechazada',
                HIRED: 'Contratado'
            },
            dashboard: {
                pageTitle: 'Panel — JobTracker',
                title: 'Panel Principal',
                welcomeBack: 'Bienvenido de nuevo, {email}',
                welcomeGuest: 'Bienvenido de nuevo',
                totalApplications: 'Total de Postulaciones',
                applicationStages: 'Etapas de Postulación',
                applied: 'Postulado',
                interviewing: 'En Entrevista',
                offer: 'Oferta',
                rejected: 'Rechazada',
                recentActivity: 'Actividad Reciente',
                applicationsThisWeek: 'Postulaciones de Esta Semana',
                addApplication: 'Agregar Postulación',
                viewAllApplications: 'Ver Todas',
                days: {
                    mon: 'Lun',
                    tue: 'Mar',
                    wed: 'Mié',
                    thu: 'Jue',
                    fri: 'Vie',
                    sat: 'Sáb',
                    sun: 'Dom'
                }
            },
            apps: {
                pageTitle: 'Postulaciones — JobTracker',
                addNewHeading: 'Agregar Nueva Postulación',
                editingHeading: 'Editar Postulación #{id}',
                companyLabel: 'Empresa',
                companyPlaceholder: 'Ingresa el nombre de la empresa',
                jobTitleLabel: 'Puesto',
                jobTitlePlaceholder: 'Ingresa el título del puesto',
                descriptionLabel: 'Descripción del Puesto',
                descriptionPlaceholder: 'Descripción opcional del puesto',
                resumeLabel: 'Currículum (CV)',
                coverLetterLabel: 'Carta de Presentación',
                currentFile: 'Archivo actual: {name}',
                appLinkLabel: 'Enlace de Postulación',
                appLinkPlaceholder: 'https://...',
                statusLabel: 'Estado',
                interviewDateLabel: 'Fecha de Entrevista',
                interviewTimeLabel: 'Hora de Entrevista',
                notesLabel: 'Notas',
                notesPlaceholder: 'Notas opcionales',
                createKanbanLabel: 'Crear también una tarjeta Kanban vinculada',
                saveBtn: 'Guardar Postulación',
                updateBtn: 'Actualizar Postulación',
                savingBtn: 'Guardando...',
                cancelEditBtn: 'Cancelar Edición',
                viewBtn: 'Actualizar Lista',
                savedHeading: 'Postulaciones Guardadas',
                keywordPlaceholder: 'Buscar por palabra clave...',
                companyFilterPlaceholder: 'Empresa...',
                allStatuses: 'Todos los Estados',
                sortNewest: 'Más Recientes',
                sortOldest: 'Más Antiguas',
                sortCompany: 'Empresa (A-Z)',
                sortInterviewDate: 'Fecha de Entrevista',
                sortStatus: 'Estado',
                perPage5: '5 / página',
                perPage10: '10 / página',
                perPage20: '20 / página',
                tableCompany: 'Empresa',
                tableTitle: 'Puesto',
                tableDescription: 'Descripción',
                tableFiles: 'Archivos',
                tableLink: 'Enlace',
                tableStatus: 'Estado',
                tableInterview: 'Entrevista',
                tableNotes: 'Notas',
                tableKanban: 'Kanban',
                tableActions: 'Acciones',
                resumeLink: 'CV',
                coverLink: 'Carta',
                openLink: 'Abrir',
                loadingApps: 'Cargando postulaciones...',
                emptyApps: 'No se encontraron postulaciones.',
                pageInfo: 'Página {page} de {totalPages} ({total} en total)',
                validationRequired: 'Ingresa al menos el nombre de la empresa y el puesto.',
                editingStatus: 'Editando postulación #{id}',
                editCancelled: 'Edición cancelada.',
                appSaved: '¡Postulación guardada!',
                appUpdated: '¡Postulación actualizada!',
                toastSaved: 'Guardada: {jobTitle} en {company}',
                toastUpdated: 'Actualizada: {jobTitle} en {company}',
                deleteConfirm: '¿Eliminar la postulación "{jobTitle}" en "{company}"? La tarjeta Kanban vinculada también se eliminará.',
                deletedToast: 'Postulación eliminada.',
                activityTitle: 'Línea de Tiempo de la Postulación',
                viewInTimeline: 'Abrir Línea de Tiempo completa',
                noTimelineYet: 'Aún no hay actividades registradas.'
            },
            companies: {
                pageTitle: 'Tablero Kanban — JobTracker',
                boardTitle: 'Mi Tablero de Postulaciones',
                addJob: '+ Agregar Empleo',
                addedOn: 'Agregado el {date}',
                notesPrefix: 'Notas: {notes}',
                noNotes: 'Sin notas aún',
                linkedApp: 'Postulación Vinculada #{id}',
                deleteConfirm: '¿Eliminar esta tarjeta Kanban? (La postulación vinculada se conservará.)',
                deletedToast: 'Tarjeta Kanban eliminada.',
                addedToast: 'Tarjeta Kanban agregada.',
                updatedToast: 'Tarjeta Kanban actualizada.',
                standaloneOption: '-- Tarjeta independiente (sin vincular) --',
                addTitleLabel: 'Puesto (opcional si se vincula)',
                addTitlePlaceholder: 'ej. Ingeniero de Software',
                addNotesLabel: 'Notas',
                addNotesPlaceholder: 'Notas opcionales',
                linkAppLabel: 'Vincular Postulación Existente',
                provideTitleOrApp: 'Ingresa un título o selecciona una postulación para vincular.',
                editModalTitle: 'Actualizar Tarjeta Kanban',
                fieldTitle: 'Título de la Tarjeta',
                fieldDate: 'Fecha',
                fieldStatus: 'Columna / Etapa',
                fieldNotes: 'Notas',
                fieldImageUrl: 'URL de imagen o ruta subida',
                fieldUploadImage: 'Subir imagen desde el dispositivo (PNG, JPG, GIF, WebP)',
                imagePreview: 'Vista Previa',
                replaceImage: 'Seleccionar Imagen',
                removeImage: 'Quitar Imagen',
                saveChanges: 'Guardar Cambios',
                savingChanges: 'Guardando...',
                uploadingImage: 'Subiendo imagen...',
                titleRequired: 'El título de la tarjeta es obligatorio.',
                invalidImageType: 'La extensión de imagen ".{ext}" no está permitida.',
                imageTooLarge: 'La imagen supera el límite máximo de {maxMb} MB.',
                imageEmpty: 'El archivo de imagen seleccionado está vacío.'
            },
            timeline: {
                pageTitle: 'Línea de Tiempo — JobTracker',
                heading: 'Línea de Tiempo',
                subtitle: 'Consulta todas las actividades y actualizaciones relacionadas con tus postulaciones.',
                searchPlaceholder: 'Buscar por empresa, puesto o fecha',
                exportPdf: 'Exportar PDF',
                exportingPdf: 'Exportando PDF...',
                exportSuccess: 'PDF de línea de tiempo exportado.',
                exportFailed: 'Error al exportar PDF: {error}',
                loading: 'Cargando tu línea de tiempo...',
                empty: 'Aún no hay actividades en tu línea de tiempo. Crea una postulación para registrar sus hitos automáticamente.',
                emptySearch: 'Ninguna actividad coincidió con tu búsqueda.',
                noInterview: 'Sin entrevista programada',
                interviewLabel: 'Entrevista: {date}',
                markInterviewCompleted: '+ Entrevista Completada',
                markOfferAccepted: '+ Oferta Aceptada',
                milestoneRecorded: 'Hito registrado en la línea de tiempo.',
                events: {
                    APPLICATION_SUBMITTED: 'Solicitud enviada',
                    INTERVIEW_SCHEDULED: 'Entrevista programada',
                    INTERVIEW_COMPLETED: 'Entrevista completada',
                    OFFER_RECEIVED: 'Oferta recibida',
                    OFFER_ACCEPTED: 'Oferta aceptada',
                    APPLICATION_REJECTED: 'Solicitud rechazada'
                }
            },
            settings: {
                pageTitle: 'Configuración — JobTracker',
                heading: 'Configuración',
                appearance: 'Apariencia',
                darkMode: 'Modo Oscuro',
                darkModeDesc: 'Cambiar a un tema de color más oscuro',
                languageSection: 'Idioma y Región',
                displayLanguage: 'Idioma de la Interfaz',
                displayLanguageDesc: 'Elige el idioma usado en toda la aplicación',
                langEn: 'Inglés (English)',
                langEs: 'Español',
                timezoneLabel: 'Zona Horaria',
                timezoneDesc: 'Se utiliza para recordatorios de entrevistas y fechas de actividad',
                useBrowserTz: 'Usar Zona Horaria del Navegador',
                notifications: 'Notificaciones',
                emailNotif: 'Notificaciones por Correo',
                emailNotifDesc: 'Recibe actualizaciones sobre tus postulaciones por correo',
                privacy: 'Privacidad',
                profileVisibility: 'Visibilidad del Perfil',
                profileVisibilityDesc: 'Controla quién puede ver tu perfil',
                visPublic: 'Público',
                visPrivate: 'Privado',
                saveSettings: 'Guardar Configuración',
                savingSettings: 'Guardando...',
                savedToast: 'Configuración guardada correctamente.',
                saveFailed: 'No se pudo guardar la configuración: {error}'
            },
            login: {
                pageTitle: 'Cuenta y Acceso — JobTracker',
                manageAccount: 'Administra Tu Cuenta',
                signUp: 'Registrarse',
                login: 'Iniciar Sesión',
                emailLabel: 'Correo electrónico:',
                emailPlaceholder: 'Ingresa tu correo',
                passwordLabel: 'Contraseña (mínimo 8 caracteres):',
                passwordPlaceholder: 'Ingresa tu contraseña',
                registerBtn: 'Registrar',
                loginBtn: 'Entrar',
                dashboardBtn: 'Panel',
                cloudSync: 'Sincronización en la Nube',
                cloudSyncDesc: 'Sincroniza tus datos de postulación entre tus dispositivos.',
                exportCsv: 'Exportar como CSV',
                exportCsvDesc: 'Exporta tus postulaciones a un archivo CSV para análisis.',
                exportBtn: 'Exportar',
                exportPdf: 'Exportar como PDF',
                exportPdfDesc: 'Genera un informe PDF de tu línea de tiempo para compartir o archivar.',
                security: 'Seguridad',
                changePassword: 'Cambiar Contraseña',
                changePasswordDesc: 'Cambia tu contraseña para mantener la seguridad de la cuenta.',
                changeBtn: 'Cambiar',
                deleteAccount: 'Eliminar Cuenta',
                deleteAccountDesc: 'Elimina tu cuenta y todos tus datos asociados de forma permanente.',
                deleteBtn: 'Eliminar',
                signInPrompt: 'Por favor inicia sesión primero.',
                accountCreated: 'Cuenta creada e iniciada.',
                loginSuccess: 'Inicio de sesión exitoso.',
                googleSuccess: 'Inicio de sesión con Google exitoso.',
                passwordUpdated: '¡Contraseña actualizada!',
                accountDeleted: 'Cuenta eliminada.',
                deleteAccountConfirm: '¿Estás seguro de eliminar tu cuenta y todas tus postulaciones? Esta acción no se puede deshacer.'
            },
            notifications: {
                title: 'Notificaciones',
                markAllRead: 'Marcar todo leído',
                markRead: 'Marcar leído',
                viewJob: 'Ver detalle',
                newJobBadge: 'Nuevo Empleo',
                reminderBadge: 'Recordatorio',
                startingNowBadge: 'Comienza Ahora',
                newJobAdded: 'Nuevo empleo agregado: {title} en {company}',
                addedOn: 'Agregado el {date}',
                scheduledFor: 'Programado: {dateTime}',
                remaining24h: 'En ~{hours} h',
                remainingMins: 'En {mins} min',
                remainingNow: 'Comenzando ahora',
                remainingPast: 'Hora programada alcanzada',
                empty: 'Aún no hay notificaciones.',
                allMarkedRead: 'Todas las notificaciones marcadas como leídas.',
                toastNewJob: 'Nuevo empleo agregado: {title} en {company}',
                toastReminder: 'Próxima entrevista: {title} en {company} ({timing})'
            },
            contacts: {
                pageTitle: 'Contactos — JobTracker',
                heading: 'Contactos',
                role: 'Desarrollador de Software',
                email: 'Correo',
                phone: 'Teléfono',
                linkedin: 'LinkedIn',
                github: 'GitHub'
            },
            resources: {
                pageTitle: 'Recursos — JobTracker',
                heading: 'Recursos',
                subheading: 'Enlaces y herramientas útiles para tu búsqueda laboral',
                linkedinTitle: 'LinkedIn',
                linkedinDesc: 'Conecta con profesionales y explora oportunidades laborales en LinkedIn.',
                linkedinLink: 'Visitar LinkedIn',
                githubTitle: 'GitHub',
                githubDesc: 'Explora proyectos de código abierto y repositorios en GitHub.',
                githubLink: 'Visitar GitHub',
                blogTitle: 'Blog en Medium',
                blogDesc: 'Lee artículos sobre ingeniería de software, consejos profesionales y tecnología.',
                blogLink: 'Leer Blog'
            },
            about: {
                pageTitle: 'Acerca de — JobTracker',
                heading: 'Acerca de JobTracker',
                p1: 'JobTracker ayuda a los candidatos a organizar sus postulaciones, entrevistas, líneas de tiempo y recordatorios en un solo lugar.',
                p2: 'Diseñado para mantener tu búsqueda laboral clara y bien organizada.'
            },
            home: {
                pageTitle: 'Inicio — JobTracker',
                heading: 'Bienvenido a JobTracker',
                getStarted: 'Comenzar'
            }
        }
    };

    function normalizeLang(raw) {
        if (!raw) return 'en';
        return String(raw).trim().toLowerCase().indexOf('es') === 0 ? 'es' : 'en';
    }

    function getLanguage() {
        var stored = localStorage.getItem(LANG_STORAGE_KEY) || localStorage.getItem(LEGACY_LANG_KEY) || 'en';
        return normalizeLang(stored);
    }

    function getTimezone() {
        return localStorage.getItem(TZ_STORAGE_KEY) || 'UTC';
    }

    function setTimezone(tz) {
        if (tz && String(tz).trim()) {
            localStorage.setItem(TZ_STORAGE_KEY, String(tz).trim());
        }
    }

    function lookup(lang, key) {
        var parts = String(key).split('.');
        var cur = DICT[lang] || DICT.en;
        for (var i = 0; i < parts.length; i++) {
            if (cur && Object.prototype.hasOwnProperty.call(cur, parts[i])) {
                cur = cur[parts[i]];
            } else {
                cur = null;
                break;
            }
        }
        if (typeof cur === 'string') return cur;
        if (lang !== 'en') return lookup('en', key);
        return key;
    }

    function t(key, vars) {
        var text = lookup(getLanguage(), key);
        if (vars && typeof vars === 'object') {
            Object.keys(vars).forEach(function (k) {
                text = text.replace(new RegExp('\\{' + k + '\\}', 'g'), String(vars[k] == null ? '' : vars[k]));
            });
        }
        return text;
    }

    function statusLabel(status) {
        var key = 'status.' + (status || 'APPLIED');
        var translated = t(key);
        return translated === key ? (status || '') : translated;
    }

    function timelineEventTitle(eventType) {
        var key = 'timeline.events.' + eventType;
        var translated = t(key);
        return translated === key ? String(eventType || '') : translated;
    }

    function getLocaleTag() {
        return getLanguage() === 'es' ? 'es-ES' : 'en-US';
    }

    function formatDate(dateInput) {
        if (!dateInput) return '';
        var raw = String(dateInput).trim();
        var langTag = getLocaleTag();
        try {
            var ymdMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
            if (ymdMatch) {
                var year = Number(ymdMatch[1]);
                var month = Number(ymdMatch[2]) - 1;
                var day = Number(ymdMatch[3]);
                var utcDate = new Date(Date.UTC(year, month, day));
                return new Intl.DateTimeFormat(langTag, {
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric',
                    timeZone: 'UTC'
                }).format(utcDate);
            }
            var parsed = new Date(raw);
            if (!isNaN(parsed.getTime())) {
                return new Intl.DateTimeFormat(langTag, {
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric',
                    timeZone: getTimezone()
                }).format(parsed);
            }
        } catch (_) {}
        return raw;
    }

    function formatDateTime(dateStr, timeStr) {
        var formattedDate = formatDate(dateStr);
        if (timeStr && String(timeStr).trim()) {
            return formattedDate ? (formattedDate + ' ' + String(timeStr).trim()) : String(timeStr).trim();
        }
        return formattedDate;
    }

    function computeMinutesUntil(dateStr, timeStr) {
        if (!dateStr || !/^\d{4}-\d{2}-\d{2}$/.test(String(dateStr).trim())) {
            return null;
        }
        try {
            var tz = getTimezone();
            var parts = String(dateStr).trim().split('-').map(Number);
            var tm = /^(\d{2}):(\d{2})$/.exec(String(timeStr || '09:00').trim());
            var hour = tm ? Number(tm[1]) : 9;
            var minute = tm ? Number(tm[2]) : 0;

            // Compute UTC instant corresponding to (parts[0]-parts[1]-parts[2] hour:minute) in tz
            var approxUtc = Date.UTC(parts[0], parts[1] - 1, parts[2], hour, minute, 0);
            var formatter = new Intl.DateTimeFormat('en-US', {
                timeZone: tz,
                year: 'numeric', month: '2-digit', day: '2-digit',
                hour: '2-digit', minute: '2-digit', second: '2-digit',
                hour12: false
            });
            var tzParts = {};
            formatter.formatToParts(new Date(approxUtc)).forEach(function (p) {
                tzParts[p.type] = Number(p.value);
            });
            var renderedAsUtc = Date.UTC(
                tzParts.year, tzParts.month - 1, tzParts.day,
                tzParts.hour === 24 ? 0 : tzParts.hour, tzParts.minute, tzParts.second
            );
            var offsetMs = renderedAsUtc - approxUtc;
            var targetUtc = approxUtc - offsetMs;
            return Math.round((targetUtc - Date.now()) / 60000);
        } catch (_) {
            return null;
        }
    }

    function formatReminderTiming(type, scheduledDate, scheduledTime) {
        var mins = computeMinutesUntil(scheduledDate, scheduledTime);
        if (mins !== null) {
            if (mins >= -15 && mins <= 5) return t('notifications.remainingNow');
            if (mins > 5 && mins <= 90) return t('notifications.remainingMins', { mins: mins });
            if (mins > 90 && mins <= 2880) return t('notifications.remaining24h', { hours: Math.max(1, Math.round(mins / 60)) });
            if (mins < -15) return t('notifications.remainingPast');
        }
        if (type === 'INTERVIEW_REMINDER_NOW') return t('notifications.remainingNow');
        if (type === 'INTERVIEW_REMINDER_1H') return t('notifications.remainingMins', { mins: 60 });
        return t('notifications.remaining24h', { hours: 24 });
    }

    function applyTranslations(root) {
        var scope = root || document;
        var lang = getLanguage();
        document.documentElement.lang = lang;

        var titleKey = document.body && document.body.getAttribute('data-page-title-i18n');
        if (titleKey) {
            document.title = t(titleKey);
        }

        scope.querySelectorAll('[data-i18n]').forEach(function (el) {
            el.textContent = t(el.getAttribute('data-i18n'));
        });
        scope.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
            el.setAttribute('placeholder', t(el.getAttribute('data-i18n-placeholder')));
        });
        scope.querySelectorAll('[data-i18n-title]').forEach(function (el) {
            el.setAttribute('title', t(el.getAttribute('data-i18n-title')));
        });
        scope.querySelectorAll('[data-i18n-aria]').forEach(function (el) {
            el.setAttribute('aria-label', t(el.getAttribute('data-i18n-aria')));
        });

        var toggleBtn = document.getElementById('jt-lang-toggle');
        if (toggleBtn) {
            toggleBtn.textContent = lang === 'es' ? 'ES' : 'EN';
            toggleBtn.setAttribute('title', lang === 'es' ? 'Cambiar a Inglés' : 'Switch to Spanish');
        }
    }

    async function setLanguage(newLang, options) {
        var lang = normalizeLang(newLang);
        localStorage.setItem(LANG_STORAGE_KEY, lang);
        localStorage.setItem(LEGACY_LANG_KEY, lang);
        applyTranslations(document);

        if (options && options.persist && window.jtFetch && window.jtAuth && window.jtAuth.getToken()) {
            try {
                await window.jtFetch('/api/auth/preferences', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ preferredLanguage: lang, timezone: getTimezone() }),
                    skipRedirect: true
                });
            } catch (_) {}
        }

        window.dispatchEvent(new CustomEvent('jt:languagechange', { detail: { language: lang } }));
        return lang;
    }

    function syncFromUser(user) {
        if (!user) return;
        var changed = false;
        if (user.preferredLanguage) {
            var serverLang = normalizeLang(user.preferredLanguage);
            if (getLanguage() !== serverLang) {
                changed = true;
            }
            localStorage.setItem(LANG_STORAGE_KEY, serverLang);
            localStorage.setItem(LEGACY_LANG_KEY, serverLang);
        }
        if (user.timezone) {
            setTimezone(user.timezone);
        }
        applyTranslations(document);
        if (changed) {
            window.dispatchEvent(new CustomEvent('jt:languagechange', { detail: { language: getLanguage() } }));
        }
    }

    window.jtI18n = {
        getLanguage: getLanguage,
        setLanguage: setLanguage,
        getTimezone: getTimezone,
        setTimezone: setTimezone,
        syncFromUser: syncFromUser,
        t: t,
        statusLabel: statusLabel,
        timelineEventTitle: timelineEventTitle,
        formatDate: formatDate,
        formatDateTime: formatDateTime,
        formatReminderTiming: formatReminderTiming,
        applyTranslations: applyTranslations
    };

    document.addEventListener('DOMContentLoaded', function () {
        applyTranslations(document);
    });
})();
