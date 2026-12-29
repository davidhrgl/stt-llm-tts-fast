# Design

## Decisions

- **Números en letras.** El modelo recibe el audio junto con su transcripción: «45» no dice cómo se pronunció; «cuarenta y cinco», sí.
- **Hasta 310 caracteres por texto.** La única grabación real disponible iba a unos 12,6 caracteres por segundo, así que son unos 25 segundos: queda margen hasta el corte de los 30. Una prueba lo comprueba.
- **Una voz por fragmento.** Se graban varias y se comparan. Unir fragmentos en una voz exigiría cambiar el backend y medir si mejora.
- **Textos en el código, no en el backend.** Son contenido fijo de la interfaz.

## Risks

- No está medido que los números mejoren la clonación. Se comprueba generando la misma frase con cada voz.
- Quien lea despacio puede llegar a los 30 segundos: el aviso le pide quitar lo que no leyó.
