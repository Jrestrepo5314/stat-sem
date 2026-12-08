# Referencia externa del PLS-SEM de la app: estima con seminr (R) los mismos modelos que tests/test_pls.py
# y escribe sus resultados en formato largo (modelo, tipo, a, b, valor).
#   Rscript validar_pls_seminr.R <encuesta_demo.csv> <salida.csv>
# Los valores que comprueba la prueba se copiaron de esa salida (seminr 2.5.0, R 4.5.3).
suppressPackageStartupMessages(library(seminr))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])

filas <- list()
poner <- function(modelo, tipo, a, b, valor) {
  filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, tipo = tipo, a = a, b = b, valor = as.numeric(valor))
}
matriz <- function(modelo, tipo, m, ceros = FALSE) {
  m <- as.matrix(unclass(m))
  for (i in rownames(m)) for (j in colnames(m)) {
    v <- m[i, j]
    if (!is.na(v) && (ceros || v != 0)) poner(modelo, tipo, i, j, v)
  }
}
volcar <- function(nombre, m) {
  s <- summary(m)
  matriz(nombre, "ruta", m$path_coef)
  matriz(nombre, "carga", m$outer_loadings)
  matriz(nombre, "peso", m$outer_weights)
  matriz(nombre, "r2", m$rSquared, ceros = TRUE)
  matriz(nombre, "fiabilidad", s$reliability, ceros = TRUE)
  matriz(nombre, "htmt", s$validity$htmt)
  matriz(nombre, "fl", s$validity$fl_criteria)
  matriz(nombre, "f2", s$fSquare)
  matriz(nombre, "total", s$total_effects)
  matriz(nombre, "indirecto_total", s$total_indirect_effects)
  matriz(nombre, "corr", cor(m$construct_scores))
  for (dep in names(s$vif_antecedents)) for (p in names(s$vif_antecedents[[dep]]))
    poner(nombre, "vif", p, dep, s$vif_antecedents[[dep]][[p]])
  for (k in names(s$validity$vif_items)) for (p in names(s$validity$vif_items[[k]]))
    poner(nombre, "vif_item", p, k, s$validity$vif_items[[k]][[p]])
  poner(nombre, "iteraciones", "", "", m$iterations)
}

# --- 1. mediación con ruta directa y un predictor observado (antigüedad tiene vacíos: solo casos completos)
d1 <- d[complete.cases(d[, c("cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "antiguedad")]), ]
mm1 <- constructs(
  composite("clima", multi_items("cli", 1:3), weights = mode_A),
  composite("compromiso", multi_items("com", 1:3), weights = mode_A),
  composite("desempeno", multi_items("des", 1:3), weights = mode_A),
  composite("antiguedad", single_item("antiguedad"))
)
sm1 <- relationships(
  paths(from = "clima", to = "compromiso"),
  paths(from = c("clima", "compromiso", "antiguedad"), to = "desempeno")
)
volcar("mediacion", estimate_pls(d1, mm1, sm1, inner_weights = path_weighting))

# --- 2. el clima como constructo formativo (modo B)
mm2 <- constructs(
  composite("clima", multi_items("cli", 1:3), weights = mode_B),
  composite("compromiso", multi_items("com", 1:3), weights = mode_A),
  composite("desempeno", multi_items("des", 1:3), weights = mode_A)
)
sm2 <- relationships(
  paths(from = "clima", to = "compromiso"),
  paths(from = c("clima", "compromiso"), to = "desempeno")
)
volcar("formativo", estimate_pls(d, mm2, sm2, inner_weights = path_weighting))

# --- 3. solo la medición: todos los constructos conectados entre sí, esquema factorial
mm3 <- constructs(
  composite("clima", multi_items("cli", 1:3), weights = mode_A),
  composite("compromiso", multi_items("com", 1:3), weights = mode_A),
  composite("desempeno", multi_items("des", 1:3), weights = mode_A)
)
sm3 <- relationships(
  paths(from = "clima", to = c("compromiso", "desempeno")),
  paths(from = "compromiso", to = "desempeno")
)
volcar("medicion", estimate_pls(d, mm3, sm3, inner_weights = path_factorial))

# --- 4. opcional: el modelo ECSI con los datos «mobi» que trae seminr (modelo grande, cadenas largas)
if (length(args) >= 3) {
  write.csv(mobi, args[3], row.names = FALSE)
  mm4 <- constructs(
    composite("Image", multi_items("IMAG", 1:5)),
    composite("Expectation", multi_items("CUEX", 1:3)),
    composite("Quality", multi_items("PERQ", 1:7)),
    composite("Value", multi_items("PERV", 1:2)),
    composite("Satisfaction", multi_items("CUSA", 1:3)),
    composite("Complaints", single_item("CUSCO")),
    composite("Loyalty", multi_items("CUSL", 1:3))
  )
  sm4 <- relationships(
    paths(from = "Image", to = c("Expectation", "Satisfaction", "Loyalty")),
    paths(from = "Expectation", to = c("Quality", "Value", "Satisfaction")),
    paths(from = "Quality", to = c("Value", "Satisfaction")),
    paths(from = "Value", to = "Satisfaction"),
    paths(from = "Satisfaction", to = c("Complaints", "Loyalty")),
    paths(from = "Complaints", to = "Loyalty")
  )
  m4 <- estimate_pls(mobi, mm4, sm4, inner_weights = path_weighting)
  volcar("ecsi", m4)
  set.seed(123)
  b <- bootstrap_model(m4, nboot = 2000, cores = 1)
  sb <- summary(b)
  bp <- sb$bootstrapped_paths
  for (i in rownames(bp)) { poner("ecsi", "boot_ee", i, "", bp[i, "Bootstrap SD"]); poner("ecsi", "boot_inf", i, "", bp[i, "2.5% CI"]); poner("ecsi", "boot_sup", i, "", bp[i, "97.5% CI"]) }
  bh <- sb$bootstrapped_HTMT
  for (i in rownames(bh)) { poner("ecsi", "boot_htmt_ee", i, "", bh[i, "Bootstrap SD"]); poner("ecsi", "boot_htmt_sup", i, "", bh[i, "97.5% CI"]) }
}

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("seminr", as.character(packageVersion("seminr")), "listo:", length(filas), "valores\n")
