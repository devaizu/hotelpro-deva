{
    'name': 'Hotel',
    'version': '18.0.1.0.0',
    'category': 'Hotel',
    'summary': 'Manajemen hotel: tipe kamar, kamar, tarif, dan reservasi',
    'description': """
Modul HotelPro — Hotel Jago Yogyakarta
======================================
Fase 1-2:
- Tipe kamar dan kamar fisik
- Rate plan, musim tarif, override per tanggal
Fase berikutnya: reservasi, siklus status, invoice & pajak.
""",
    'author': 'HotelPro',
    'license': 'LGPL-3',
    'depends': ['base', 'contacts', 'mail', 'account'],
    'data': [
        'security/hotel_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence.xml',
        'data/account_tax_hotel.xml',
        'data/hotel_product_denda.xml',
        'views/hotel_room_type_views.xml',
        'views/hotel_reservation_views.xml',
        'views/hotel_night_audit_views.xml',
        'views/hotel_config_settings_views.xml',
        'views/hotel_room_views.xml',
        'views/hotel_room_closure_views.xml',
        'views/hotel_rate_plan_views.xml',
        'views/hotel_account_payment_views.xml',
        'views/hotel_user_views.xml',
    ],
    'application': True,
    'installable': True,
    'assets': {
        'web.assets_backend': [
            'hotel/static/src/room_plan/room_plan_view.js',
            'hotel/static/src/room_plan/room_plan_view.xml',
            'hotel/static/src/room_plan/room_plan.scss',
            'hotel/static/src/business_date/business_date_view.js',
            'hotel/static/src/business_date/business_date_view.xml',
            'hotel/static/src/business_date/business_date.scss',
            'hotel/static/src/detail_availability/detail_availability_view.js',
            'hotel/static/src/detail_availability/detail_availability_view.xml',
            'hotel/static/src/detail_availability/detail_availability.scss',
        ],
    },
    'demo': [
        'data/hotel_demo.xml',
    ],
}
