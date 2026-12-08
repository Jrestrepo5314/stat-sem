# Referencia externa de PLSpredict (seminr) y del mapa de importancia-rendimiento, IPMA (cSEM).
# Escribe en formato largo (modelo, tipo, a, b, valor).
#   Rscript validar_prediccion_ipma.R <encuesta_demo.csv> <salida.csv>
#
# PLSpredict se hace dejando un caso fuera cada vez (noFolds = NULL): así no depende del azar del reparto
# en pliegues y se puede cotejar cifra a cifra. Q2predict no lo da seminr: se calcula aquí con su definición
# (1 - suma de errores al cuadrado / suma de cuadrados frente a la media de la muestra de entrenamiento).
# IPMA: cSEM trabaja en la escala de los datos; para tenerlo de 0 a 100, como SmartPLS, los datos se
# llevan antes a esa escala.
suppressPackageStartupMessages(library(seminr))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
filas <- list()
poner <- function(modelo, tipo, a, b, valor) {
  filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, tipo = tipo, a = a, b = b, valor = as.numeric(valor))
}

# ---------------------------------------------------------------- PLSpredict (seminr)
mm <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  composite("desempeno", multi_items("des", 1:3))
)
sm <- relationships(paths(from = "clima", to = c("compromiso", "desempeno")), paths(from = "compromiso", to = "desempeno"))
items <- c(paste0("cli", 1:3), paste0("com", 1:3), paste0("des", 1:3))
m <- estimate_pls(d[, items], mm, sm, inner_weights = path_weighting)
p <- predict_pls(m, technique = predict_DA, noFolds = NULL)
s <- summary(p)
for (tabla in c("PLS_out_of_sample", "LM_out_of_sample", "PLS_in_sample", "LM_in_sample")) {
  t <- s[[tabla]]
  for (i in rownames(t)) for (j in colnames(t)) poner("mediacion", tabla, j, i, t[i, j])
}
n <- nrow(d)
for (j in colnames(p$items$PLS_out_of_sample_residuals)) {
  y <- d[, j]
  media_sin_el_caso <- (sum(y) - y) / (n - 1)
  sso <- sum((y - media_sin_el_caso)^2)
  poner("mediacion", "q2_pls", j, "", 1 - sum(p$items$PLS_out_of_sample_residuals[, j]^2) / sso)
  poner("mediacion", "q2_lm", j, "", 1 - sum(p$items$lm_out_of_sample_residuals[, j]^2) / sso)
}

# ---------------------------------------------------------------- IPMA (cSEM)
suppressPackageStartupMessages(library(cSEM))
ipma <- function(nombre, datos, modelo) {
  r <- csem(.data = datos, .model = modelo, .PLS_modes = "modeA", .PLS_weight_scheme_inner = "path")
  x <- suppressWarnings(doIPMA(r))
  imp <- x$Construct$Importance
  for (i in rownames(imp)) for (j in colnames(imp)) if (imp[i, j] != 0) poner(nombre, "importancia", j, i, imp[i, j])
  for (k in names(x$Construct$Performance)) poner(nombre, "rendimiento", k, "", x$Construct$Performance[[k]])
  ind <- x$Indicator$Importance
  for (i in rownames(ind)) for (j in colnames(ind)) if (ind[i, j] != 0) poner(nombre, "importancia_indicador", j, i, ind[i, j])
  for (k in names(x$Indicator$Performance)) poner(nombre, "rendimiento_indicador", k, "", x$Indicator$Performance[[k]])
}
a100 <- function(x, lo, hi) (x - lo) / (hi - lo) * 100
e <- d[, items]
for (j in items) e[[j]] <- a100(e[[j]], 1, 5)
ipma("ipma", e, "
  clima <~ cli1 + cli2 + cli3
  compromiso <~ com1 + com2 + com3
  desempeno <~ des1 + des2 + des3
  compromiso ~ clima
  desempeno ~ clima + compromiso")

# con una variable medida en otra escala (años de antigüedad): se lleva a 0-100 con su mínimo y su máximo observados
f <- d[complete.cases(d[, c(items, "antiguedad")]), c(items, "antiguedad")]
for (j in items) f[[j]] <- a100(f[[j]], 1, 5)
f$antiguedad <- a100(f$antiguedad, min(f$antiguedad), max(f$antiguedad))
ipma("ipma_mixto", f, "
  clima <~ cli1 + cli2 + cli3
  compromiso <~ com1 + com2 + com3
  desempeno <~ des1 + des2 + des3
  anti <~ antiguedad
  compromiso ~ clima + anti
  desempeno ~ clima + compromiso + anti")

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
