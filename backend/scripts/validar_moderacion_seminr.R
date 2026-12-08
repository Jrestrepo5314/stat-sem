# Referencia externa de la moderación en PLS-SEM (dos etapas) y del remuestreo de efectos indirectos
# en el SEM por covarianzas (lavaan). Escribe en formato largo (modelo, tipo, a, b, valor).
#   Rscript validar_moderacion_seminr.R <encuesta_demo.csv> <salida.csv>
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

# --- 1. la antigüedad (observada) modera el efecto del compromiso sobre el desempeño
d1 <- d[complete.cases(d[, c("cli1", "cli2", "cli3", "com1", "com2", "com3", "des1", "des2", "des3", "antiguedad")]), ]
mm1 <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  composite("desempeno", multi_items("des", 1:3)),
  composite("antiguedad", single_item("antiguedad")),
  interaction_term(iv = "compromiso", moderator = "antiguedad", method = two_stage)
)
sm1 <- relationships(
  paths(from = "clima", to = "compromiso"),
  paths(from = c("clima", "compromiso", "antiguedad", "compromiso*antiguedad"), to = "desempeno")
)
m1 <- estimate_pls(d1, mm1, sm1, inner_weights = path_weighting)
matriz("mod_observada", "ruta", m1$path_coef)
matriz("mod_observada", "r2", m1$rSquared)
matriz("mod_observada", "carga", m1$outer_loadings)

# --- 2. el clima (constructo) modera el efecto del compromiso sobre el desempeño
mm2 <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  composite("desempeno", multi_items("des", 1:3)),
  interaction_term(iv = "compromiso", moderator = "clima", method = two_stage)
)
sm2 <- relationships(
  paths(from = "clima", to = "compromiso"),
  paths(from = c("clima", "compromiso", "compromiso*clima"), to = "desempeno")
)
m2 <- estimate_pls(d, mm2, sm2, inner_weights = path_weighting)
matriz("mod_constructo", "ruta", m2$path_coef)
matriz("mod_constructo", "r2", m2$rSquared)
matriz("mod_constructo", "carga", m2$outer_loadings)
set.seed(7)
b2 <- summary(bootstrap_model(m2, nboot = 2000, cores = 1))$bootstrapped_paths
for (i in rownames(b2)) { poner("mod_constructo", "boot_ee", i, "", b2[i, "Bootstrap SD"]); poner("mod_constructo", "boot_inf", i, "", b2[i, "2.5% CI"]); poner("mod_constructo", "boot_sup", i, "", b2[i, "97.5% CI"]) }

# --- 3. SEM por covarianzas con lavaan: efecto indirecto con remuestreo
if (requireNamespace("lavaan", quietly = TRUE)) {
  modelo <- "
    clima =~ cli1 + cli2 + cli3
    compromiso =~ com1 + com2 + com3
    desempeno =~ des1 + des2 + des3
    compromiso ~ a*clima
    desempeno ~ c*clima + b*compromiso
    indirecto := a*b
    total := c + a*b
  "
  set.seed(7)
  f <- lavaan::sem(modelo, data = d, se = "bootstrap", bootstrap = 1000)
  pe <- lavaan::parameterEstimates(f, boot.ci.type = "perc", standardized = TRUE)
  for (n in c("indirecto", "total")) {
    fila <- pe[pe$label == n, ]
    poner("lavaan", "est", n, "", fila$est); poner("lavaan", "ee", n, "", fila$se)
    poner("lavaan", "inf", n, "", fila$ci.lower); poner("lavaan", "sup", n, "", fila$ci.upper)
    poner("lavaan", "std", n, "", fila$std.all)
  }
  # un predictor observado y una interacción entre observadas (producto de las variables centradas)
  d3 <- d1
  d3$int <- (d3$antiguedad - mean(d3$antiguedad)) * (d3$salario - mean(d3$salario))
  f3 <- lavaan::sem("des1 ~ antiguedad + salario + int", data = d3)
  pe3 <- lavaan::parameterEstimates(f3)
  for (v in c("antiguedad", "salario", "int")) poner("lavaan_obs", "est", v, "des1", pe3[pe3$lhs == "des1" & pe3$rhs == v, "est"])
}

write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
