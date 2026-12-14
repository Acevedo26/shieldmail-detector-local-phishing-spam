"""Generación de dataset sintético y entrenamiento del clasificador local."""

import csv
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.ml.classifier import LocalClassifier, LABELS


def create_dataset(path: str | Path) -> List[Dict[str, str]]:
    """
    Genera dataset sintético balanceado (640 muestras, 160 por clase).

    Args:
        path: Ruta donde guardar el CSV.

    Returns:
        Lista de filas generadas.
    """
    templates: Dict[str, List[Tuple[str, str]]] = {
        'safe': [
            # Original templates
            ('Reunión de equipo', 'Adjunto la agenda de la reunión semanal. Revisaremos el proyecto y las tareas pendientes.'),
            ('Confirmación de cita', 'La cita quedó programada para el próximo martes. Gracias por confirmar.'),
            ('Informe mensual', 'El informe está disponible en la carpeta compartida del equipo.'),
            ('Documento solicitado', 'Te envío el documento solicitado para que puedas revisarlo con calma.'),
            # Expanded safe templates - conversational, everyday emails
            ('Almuerzo mañana', '¿Vamos a almorzar mañana? Hay un lugar nuevo cerca de la oficina.'),
            ('Saludo casual', 'Hola, ¿cómo estás? Espero que tengas un buen día.'),
            ('Reunión de trabajo', 'La reunión de trabajo será a las 10 de la mañana en la sala de conferencias.'),
            ('Entrega de proyecto', 'He terminado el proyecto y lo he subido al repositorio. Por favor revisa cuando puedas.'),
            ('Confirmación de asistencia', 'Confirmo mi asistencia al evento del viernes. Nos vemos allí.'),
            ('Consulta interna', 'Tengo una duda sobre el proceso nuevo. ¿Podrías ayudarme cuando tengas un momento?'),
            ('Actualización de estado', 'El estado del ticket cambió a completado. Gracias por tu ayuda.'),
            ('Invitación a café', '¿Te apetece un café después de la reunión? Tengo algo que contarte.'),
            ('Recordatorio suave', 'Solo un recordatorio: la entrega es el viernes. Avísame si necesitas más tiempo.'),
            ('Agradecimiento', 'Muchas gracias por tu ayuda con el informe. Ha quedado muy bien.'),
            ('Planificación', 'Para la semana que viene, necesitamos organizar el calendario del equipo.'),
            ('Compartir archivo', 'Te comparto el archivo con los datos actualizados. Está en la carpeta compartida.'),
            ('Felicitación', '¡Enhorabuena por el logro! Te lo mereces.'),
            ('Coordinación', '¿Qué día te viene bien para la videollamada? Yo estoy libre el miércoles por la tarde.'),
            ('Información general', 'El nuevo manual de procedimientos ya está disponible en la intranet.'),
        ],
        'spam': [
            # Original templates
            ('Oferta especial', 'Aprovecha este descuento exclusivo y compra ahora. Promoción disponible por tiempo limitado.'),
            ('Ganaste un premio', 'Participa y recibe regalos gratis. Oferta para nuevos clientes.'),
            ('Promoción de temporada', 'Descuento especial en nuestros productos. Visita nuestra tienda para conocer la oferta.'),
            ('Publicidad semanal', 'Conoce nuestras novedades y promociones de esta semana.'),
            # Expanded spam templates
            ('Descuento exclusivo', 'Descuento del 50% solo por hoy. Compra ahora y ahorra.'),
            ('Regalo gratis', 'Te has ganado un regalo gratis. Solo haz clic aquí para reclamarlo.'),
            ('Oferta limitada', 'Últimas unidades con descuento. No te pierdas esta oportunidad única.'),
            ('Promoción especial', 'Oferta especial para ti. Descuento en todos los productos hasta agotar existencias.'),
            ('Gana dinero', 'Gana dinero desde casa fácilmente. Solo necesitas registrarte ahora.'),
            ('Suscripción', 'Suscríbete a nuestra newsletter y recibe un 10% de descuento en tu primera compra.'),
            ('Liquidación', 'Liquidación total: todo al 70% de descuento. Solo esta semana.'),
            ('Cupones', 'Tienes cupones de descuento esperando. Canjéalos antes de que expiren.'),
        ],
        'phishing': [
            # Original templates
            ('Cuenta suspendida', 'Tu cuenta será bloqueada hoy. Verifica tu contraseña inmediatamente en http://bit.ly/secure-login para evitar la suspensión.'),
            ('Verificación urgente', 'Confirma tus credenciales y datos bancarios ahora para mantener el acceso a tu cuenta.'),
            ('Alerta de seguridad', 'Detectamos un acceso irregular. Inicia sesión y verifica tu contraseña en http://tinyurl.com/account.'),
            ('Último aviso', 'La cuenta será suspendida en 24 horas. Confirma tus datos en el enlace indicado.'),
            # Expanded phishing templates
            ('Restablecer contraseña', 'Hemos detectado un intento de acceso sospechoso. Restablece tu contraseña aquí: http://phish.site/reset'),
            ('Verificación de identidad', 'Para proteger tu cuenta, necesitamos verificar tu identidad. Ingresa tus datos en el enlace.'),
            ('Actividad sospechosa', 'Se detectó actividad sospechosa en tu cuenta. Verifica tu información ahora: http://fake.bank/verify'),
            ('Problema de pago', 'Tu pago no se pudo procesar. Actualiza tus datos bancarios en: http://payment.fake/update'),
            ('Entrega fallida', 'No pudimos entregar tu paquete. Confirma tu dirección en el enlace: http://delivery.scam/confirm'),
            ('Factura pendiente', 'Tienes una factura pendiente. Descarga el adjunto y paga inmediatamente.'),
            ('Soporte técnico', 'Tu computadora tiene un virus. Llama a este número o descarga el software: http://tech.scam/fix'),
            ('Premio falso', '¡Felicidades! Has ganado un iPhone. Reclama tu premio aquí: http://prize.fake/claim'),
            ('Actualización de seguridad', 'Actualización de seguridad requerida. Inicia sesión para continuar: http://security.fake/login'),
            ('Cierre de cuenta', 'Tu cuenta será cerrada en 48 horas. Confirma tus datos para evitarlo: http://close.fake/confirm'),
        ],
        'suspicious': [
            # Original templates
            ('Actividad inusual', 'Se detectó una actividad inusual en tu perfil. Revisa el aviso y contacta al soporte si no reconoces el movimiento.'),
            ('Solicitud de actualización', 'Necesitamos actualizar algunos datos de contacto. Consulta con el departamento responsable antes de continuar.'),
            ('Aviso de documento', 'Hay un documento pendiente de revisión. Comprueba el remitente y el contexto antes de abrir enlaces.'),
            ('Notificación importante', 'Se requiere una revisión de seguridad. No compartas información sensible por correo.'),
            # Expanded suspicious templates
            ('Cambio de política', 'Se han actualizado nuestros términos de servicio. Revisa los cambios en el enlace adjunto.'),
            ('Encuesta interna', 'Por favor completa esta encuesta interna. El enlace expira en 24 horas.'),
            ('Nuevo acceso', 'Se ha iniciado sesión desde un nuevo dispositivo. Si no fuiste tú, contacta a soporte.'),
            ('Verificación de correo', 'Por favor verifica tu dirección de correo haciendo clic en el siguiente enlace.'),
            ('Actualización de perfil', 'Tu perfil necesita ser actualizado. Accede al portal para completar la información.'),
            ('Recordatorio de seguridad', 'Recordatorio: cambia tu contraseña regularmente. Usa el enlace seguro del portal.'),
            ('Solicitud de aprobación', 'Se requiere tu aprobación para el documento adjunto. Revisa y aprueba.'),
            ('Notificación de sistema', 'El sistema detectó múltiples intentos de acceso. Revisa la actividad reciente.'),
        ],
    }

    rng = random.Random(2026)
    rows: List[Dict[str, str]] = []
    variants = [
        ' Por favor, revisa el mensaje.',
        ' Gracias por tu atención.',
        ' Este aviso es automático.',
        ' Contacta al equipo si tienes dudas.',
        ' Referencia interna: caso {n}.',
        ' Saludos cordiales.',
        ' Quedo a la espera de tu respuesta.',
        ' Atentamente, el equipo de soporte.',
        ' Este mensaje es confidencial.',
        ' No respondas a este correo.',
    ]

    for label, items in templates.items():
        for i in range(160):
            subject, body = items[i % len(items)]
            suffix = variants[i % len(variants)].format(n=i)
            rows.append({
                'subject': subject + ('' if i % 3 else ' - Notificación'),
                'body': body + suffix,
                'label': label,
            })

    rng.shuffle(rows)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=['subject', 'body', 'label'])
        w.writeheader()
        w.writerows(rows)
    return rows


def train(data_path: str | Path, model_path: str | Path) -> Tuple[LocalClassifier, Dict[str, Any]]:
    """
    Entrena el clasificador y guarda modelo + métricas.

    Args:
        data_path: CSV con columnas subject, body, label.
        model_path: Ruta donde guardar model.json.

    Returns:
        Tupla (modelo_entrenado, métricas_dict).
    """
    data_path = Path(data_path)
    if not data_path.exists():
        create_dataset(data_path)
    
    with open(data_path, newline='', encoding='utf8') as source:
        rows = list(csv.DictReader(source))

    rng = random.Random(2026)
    rng.shuffle(rows)

    # División reproducible 80/20 estratificada
    train_rows: List[Dict[str, str]] = []
    test_rows: List[Dict[str, str]] = []
    for label in LABELS:
        group = [r for r in rows if r['label'] == label]
        train_rows += group[:128]
        test_rows += group[128:]

    model = LocalClassifier().fit(train_rows, epochs=180)
    correct = 0
    confusion: Dict[str, Dict[str, int]] = {actual: {pred: 0 for pred in LABELS} for actual in LABELS}

    for r in test_rows:
        pred, _, _ = model.predict(r['subject'] + ' ' + r['body'])
        correct += pred == r['label']
        confusion[r['label']][pred] += 1

    accuracy = correct / len(test_rows)
    precisions: List[float] = []
    recalls: List[float] = []
    f1s: List[float] = []

    for label in LABELS:
        tp = confusion[label][label]
        fp = sum(confusion[a][label] for a in LABELS if a != label)
        fn = sum(confusion[label][p] for p in LABELS if p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        precisions.append(precision)
        recalls.append(recall)
        f1s.append(f1)

    metrics = {
        'accuracy': accuracy,
        'precision_macro': sum(precisions) / 4,
        'recall_macro': sum(recalls) / 4,
        'f1_macro': sum(f1s) / 4,
        'confusion': confusion,
        'test_count': len(test_rows),
        'train_count': len(train_rows),
    }

    model.save(model_path)
    Path(model_path).with_name('metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf8')
    return model, metrics


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    data = root / 'data/dataset/emails.csv'
    model = root / 'models/model.json'
    create_dataset(data)
    m, metrics = train(data, model)
    print(metrics)