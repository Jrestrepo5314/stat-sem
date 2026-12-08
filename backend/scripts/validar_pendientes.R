# Referencia externa del gráfico de pendientes simples: la altura de cada recta en sus dos extremos.
#   PLS-SEM: la misma cuenta de slope_analysis() de seminr sobre el modelo con interacción en dos etapas.
#   Covarianzas (variables medidas): predict() de lm() con el producto de las variables centradas.
#   Rscript validar_pendientes.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(seminr))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
filas <- list()
poner <- function(modelo, nivel, extremo, valor) filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, nivel = nivel, extremo = extremo, valor = as.numeric(valor))

# --- 1. PLS: el clima modera el efecto del compromiso sobre el desempeño
mm <- constructs(
  composite("clima", multi_items("cli", 1:3)),
  composite("compromiso", multi_items("com", 1:3)),
  composite("desempeno", multi_items("des", 1:3)),
  interaction_term(iv = "compromiso", moderator = "clima", method = two_stage)
)
sm <- relationships(
  paths(from = "clima", to = "compromiso"),
  paths(from = c("clima", "compromiso", "compromiso*clima"), to = "desempeno")
)
m <- estimate_pls(d, mm, sm, inner_weights = path_weighting)
# la matriz de slope_analysis(): columnas = (predictor, producto, moderador)
mat <- matrix(c(-1, 1, -1, -1, 0, 0, -1, -1, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 1, -1, -1, 1, 0, 0, 1, 1, 1), nrow = 9, ncol = 3, byrow = TRUE)
res <- mat %*% m$path_coef[c("compromiso", "compromiso*clima", "clima"), "desempeno"]
for (k in 1:3) { poner("pls", c(-1, 0, 1)[k], "izq", res[k]); poner("pls", c(-1, 0, 1)[k], "der", res[6 + k]) }

# --- 2. variables medidas: el salario modera el efecto de la antigüedad sobre des1
d3 <- d[complete.cases(d[, c("antiguedad", "salario", "des1")]), ]
d3$x <- d3$antiguedad - mean(d3$antiguedad)
d3$m <- d3$salario - mean(d3$salario)
f <- lm(des1 ~ x + m + I(x * m), data = d3)
for (nivel in c(-1, 0, 1)) for (e in c("izq", "der")) {
  nuevo <- data.frame(x = ifelse(e == "izq", -1, 1) * sd(d3$antiguedad), m = nivel * sd(d3$salario))
  poner("observadas", nivel, e, predict(f, nuevo))
}
poner("observadas", 0, "x0", mean(d3$antiguedad) - sd(d3$antiguedad)); poner("observadas", 0, "x1", mean(d3$antiguedad) + sd(d3$antiguedad))
write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
