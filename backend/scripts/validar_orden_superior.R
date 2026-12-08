# Referencia externa de los constructos de orden superior: seminr (PLS-SEM en dos etapas) y lavaan
# (segundo orden en el SEM por covarianzas). Escribe en formato largo (modelo, tipo, a, b, valor).
#   Rscript validar_orden_superior.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(seminr))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
filas <- list()
poner <- function(modelo, tipo, a, b, valor) {
  filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, tipo = tipo, a = a, b = b, valor = as.numeric(valor))
}
matriz <- function(modelo, tipo, m) {
  m <- as.matrix(unclass(m))
  for (i in rownames(m)) for (j in colnames(m)) if (!is.na(m[i, j]) && m[i, j] != 0) poner(modelo, tipo, i, j, m[i, j])
}
volcar <- function(nombre, m) {
  s <- summary(m)
  matriz(nombre, "ruta", m$path_coef)
  matriz(nombre, "carga", m$outer_loadings)
  matriz(nombre, "peso", m$outer_weights)
  matriz(nombre, "r2", m$rSquared)
  matriz(nombre, "fiabilidad", s$reliability)
  matriz(nombre, "htmt", s$validity$htmt)
  matriz(nombre, "ruta1", m$first_stage_model$path_coef)
  matriz(nombre, "carga1", m$first_stage_model$outer_loadings)
}

# --- 1. «actitud» reflectiva de segundo orden (clima y compromiso) que explica el desempeño
mm1 <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  higher_composite("actitud", dimensions = c("clima", "compromiso"), method = two_stage, weights = mode_A),
  composite("desempeno", multi_items("des", 1:3))
)
sm1 <- relationships(paths(from = "actitud", to = "desempeno"))
volcar("reflectivo", estimate_pls(d, mm1, sm1, inner_weights = path_weighting))

# --- 2. «actitud» formativa de segundo orden, con un antecedente observado y una consecuencia
d2 <- d[complete.cases(d[, c("cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "antiguedad")]), ]
mm2 <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  higher_composite("actitud", dimensions = c("clima", "compromiso"), method = two_stage, weights = mode_B),
  composite("desempeno", multi_items("des", 1:3)),
  composite("antiguedad", single_item("antiguedad"))
)
sm2 <- relationships(paths(from = "antiguedad", to = "actitud"), paths(from = c("actitud", "antiguedad"), to = "desempeno"))
volcar("formativo", estimate_pls(d2, mm2, sm2, inner_weights = path_weighting))

# --- 3. lavaan: segundo orden por covarianzas
if (requireNamespace("lavaan", quietly = TRUE)) {
  f <- lavaan::sem("
    clima =~ cli1 + cli2 + cli3
    compromiso =~ com1 + com2 + com3
    desempeno =~ des1 + des2 + des3
    actitud =~ clima + compromiso
    desempeno ~ actitud", data = d)
  pe <- lavaan::standardizedSolution(f)
  for (i in which(pe$op %in% c("=~", "~"))) poner("lavaan", pe$op[i], pe$lhs[i], pe$rhs[i], pe$est.std[i])
  m <- lavaan::fitMeasures(f, c("chisq", "df", "cfi", "rmsea"))
  for (k in names(m)) poner("lavaan", "ajuste", k, "", m[[k]])
  r <- lavaan::lavInspect(f, "cor.lv")
  for (i in rownames(r)) for (j in colnames(r)) if (i < j) poner("lavaan", "corr", i, j, r[i, j])
}

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
