import { Component } from '@angular/core';
import { IonBackButton } from '@ionic/angular/ion-back-button';
import { IonButtons } from '@ionic/angular/ion-buttons';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';

@Component({
  selector: 'app-acerca',
  imports: [IonHeader, IonToolbar, IonButtons, IonBackButton, IonTitle, IonContent, IonCard],
  template: `
    <ion-header>
      <ion-toolbar>
        <ion-buttons slot="start"><ion-back-button defaultHref="" text="Inicio" /></ion-buttons>
        <ion-title>Acerca de</ion-title>
      </ion-toolbar>
    </ion-header>
    <ion-content>
      <main class="page-shell">
        <h1>Acerca de</h1>
        <ion-card class="panel">
          <p>
            Mapa de errores es una herramienta que busca el error conceptual detrás de una respuesta incorrecta en
            preguntas de alternativas de matemática.
          </p>
          <p>
            El diagnóstico es una hipótesis: una heurística transparente que no ha sido validada con estudiantes reales.
            Puede equivocarse y no reemplaza el criterio del profesor.
          </p>
          <p>
            Es una demo técnica. Las 28 preguntas son inventadas y sus errores salen de un catálogo en borrador; ni las
            preguntas ni las etiquetas han sido revisadas por profesores. Esa revisión queda fuera del alcance de esta
            versión.
          </p>
          <p>
            Nada sale del dispositivo: la aplicación no tiene cuentas, no envía tus respuestas a ningún servidor y no usa
            analítica.
          </p>
        </ion-card>
      </main>
    </ion-content>
  `,
})
export class AcercaPage {}
