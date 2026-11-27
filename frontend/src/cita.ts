// Cómo se cita la aplicación: el documento de trabajo que la describe (Zenodo).
// El DOI es el de «todas las versiones»: lleva siempre a la más reciente.

export const DOI = '10.5281/zenodo.24600176'
export const URL_DOI = `https://doi.org/${DOI}`

export const CITA_APA =
  'Restrepo-Morales, J. A. (2026). Estadística · SEM: una aplicación web gratuita para el análisis estadístico y los modelos de ' +
  `ecuaciones estructurales en la formación de investigadores (Documento de trabajo). Zenodo. ${URL_DOI}`

export const CITA_SEMOPY =
  'Igolkina, A. A., y Meshcheryakov, G. (2020). semopy: A Python package for structural equation modeling. ' +
  'Structural Equation Modeling: A Multidisciplinary Journal, 27(6), 952-963. https://doi.org/10.1080/10705511.2019.1704289'

export const CITA_BIBTEX = `@techreport{restrepomorales2026estadisticasem,
  author      = {Restrepo-Morales, Jorge An{\\'i}bal},
  title       = {Estad{\\'i}stica · SEM: una aplicaci{\\'o}n web gratuita para el an{\\'a}lisis estad{\\'i}stico y los modelos de ecuaciones estructurales en la formaci{\\'o}n de investigadores},
  type        = {Documento de trabajo},
  institution = {Zenodo},
  year        = {2026},
  doi         = {${DOI}},
  url         = {${URL_DOI}}
}`

/** La frase para el apartado de método, con la fecha de hoy. */
export function fraseMetodo(): string {
  const hoy = new Date().toLocaleDateString('es-CO', { day: 'numeric', month: 'long', year: 'numeric' })
  return `Los análisis se realizaron en Estadística · SEM (Restrepo-Morales, 2026), consultada el ${hoy}.`
}
