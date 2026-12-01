import type { Lang, Msg } from './define';
import admin from './messages/admin';
import boletin from './messages/boletin';
import common from './messages/common';
import docencia from './messages/docencia';
import estudiante from './messages/estudiante';
import academic from './messages/academic';
import admisiones from './messages/admisiones';
import publicSite from './messages/public';
import rectoria from './messages/rectoria';
import sala from './messages/sala';
import settings from './messages/settings';
import shared from './messages/shared';
import shell from './messages/shell';
import titles from './messages/titles';

// One file per area keeps the work separable; keys are prefixed by area ('rect.*', 'est.*'…).
const areas = [common, shell, settings, titles, shared, rectoria, academic, docencia, estudiante, publicSite, sala, boletin, admisiones, admin];

export const MESSAGES: Record<Lang, Record<string, Msg>> = {
  es: Object.assign({}, ...areas.map((a) => a.es)),
  en: Object.assign({}, ...areas.map((a) => a.en)),
};
