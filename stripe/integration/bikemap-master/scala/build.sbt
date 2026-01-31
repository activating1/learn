lazy val root = (project in file(".")).
  settings(
    inThisBuild(List(
      organization := "com.stripe.interview",
      scalaVersion := "2.13.14"
    )),
    name := "demo",
    version := "1.0-SNAPSHOT"
  )

Compile / run / mainClass := Some("com.stripe.interview.Main")

libraryDependencies ++= Seq(
  "org.scalatest" %% "scalatest" % "3.2.19" % Test,
  "com.lihaoyi" %% "upickle" % "3.3.1",
  "com.squareup.okhttp3" % "okhttp" % "4.12.0"
)
