# Design

## Decisions

- **Números en letras.** El modelo recibe el audio junto con su transcripción: «45» no dice cómo se pronunció; «cuarenta y cinco», sí.
- **Hasta 310 caracteres por texto.** La única grabación real disponible iba a unos 12,6 caracteres por segundo, así que son unos 25 segundos: queda margen hasta el corte de los 30. Una prueba lo comprueba.
- **Unir fragmentos, aparte.** Exige cambiar el backend y medir: se hace en `add-multi-clip-cloning`.
- **Textos en el código, no en el backend.** Son contenido fijo de la interfaz.

## Risks

- No está medido que los números mejoren la clonación. Se comprueba generando la misma frase con cada voz.
- Quien lea despacio puede llegar a los 30 segundos: el aviso le pide quitar lo que no leyó.
