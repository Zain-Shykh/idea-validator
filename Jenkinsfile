pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
        timeout(time: 5, unit: 'HOURS')
    }
    parameters {
        choice(name: 'DELIVERY_MODE', choices: ['release', 'rehearse', 'rehearse-failure'],
            description: 'Rehearsals exercise the delivery gates without credentials or cluster writes.')
        string(name: 'A10_SMOKE_URL', defaultValue: 'https://idea-validator.local',
            description: 'Dedicated test Ingress. TLS certificates must be trusted by the worker.')
    }
    triggers {
        pollSCM('H/2 * * * *')
        cron('H H(1-4) * * *')
    }
    stages {
        stage('Checkout') {
            steps {
                dir('source') {
                    deleteDir()
                    checkout scm
                    script {
                        env.ARTIFACT_DIR = "delivery-${env.BUILD_NUMBER}"
                        env.RELEASE_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    }
                }
            }
        }
        stage('Rehearse delivery checks') {
            when { expression { return params.DELIVERY_MODE != 'release' } }
            steps {
                dir('source') {
                    sh 'python3 -m unittest discover -s ci/delivery/tests -v'
                    sh 'scripts/push_images.sh --dry-run'
                    sh 'python3 -m ci.delivery.release render --revision "$RELEASE_SHA" --manifest ../$ARTIFACT_DIR/release.yaml'
                    sh '''
                        if [ "$DELIVERY_MODE" = rehearse-failure ]; then
                            printf '%s\n' 'Controlled failing scan gate; no publication or deployment.'
                            exit 1
                        fi
                    '''
                }
            }
        }
        stage('Check delivery target') {
            when { expression { return params.DELIVERY_MODE == 'release' } }
            steps {
                dir('source') {
                    withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                        sh '''
                            set +x
                            git fetch --no-tags origin refs/heads/main
                            git merge-base --is-ancestor "$RELEASE_SHA" FETCH_HEAD
                            python3 -c 'from ci.delivery.cluster import guard; guard()'
                        '''
                    }
                }
            }
        }
        stage('Build and tag') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    not { triggeredBy 'TimerTrigger' }
                }
            }
            steps {
                dir('source') {
                    sh 'scripts/push_images.sh --build'
                }
            }
        }
        stage('Scan images') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    not { triggeredBy 'TimerTrigger' }
                }
            }
            steps {
                dir('source') {
                    sh 'scripts/push_images.sh --scan'
                }
            }
        }
        stage('Push to GHCR') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    not { triggeredBy 'TimerTrigger' }
                }
            }
            steps {
                dir('source') {
                    withCredentials([usernamePassword(credentialsId: 'ghcr-token',
                        usernameVariable: 'GHCR_USERNAME', passwordVariable: 'GHCR_TOKEN')]) {
                        sh '''
                            set +x
                            set -eu
                            DOCKER_CONFIG=$(mktemp -d)
                            export DOCKER_CONFIG
                            trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                            printf '%s\n' "$GHCR_TOKEN" | docker login ghcr.io --username "$GHCR_USERNAME" --password-stdin
                            unset GHCR_TOKEN
                            scripts/push_images.sh --publish
                        '''
                    }
                }
            }
        }
        stage('Render release') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    not { triggeredBy 'TimerTrigger' }
                }
            }
            steps {
                dir('source') {
                    sh 'python3 -m ci.delivery.release render --revision "$RELEASE_SHA" --manifest ../$ARTIFACT_DIR/release.yaml'
                }
            }
        }
        stage('Deploy and smoke test') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    not { triggeredBy 'TimerTrigger' }
                }
            }
            steps {
                dir('source') {
                    withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                        sh 'python3 -m ci.delivery.release deploy --revision "$RELEASE_SHA" --manifest ../$ARTIFACT_DIR/release.yaml'
                    }
                }
            }
        }
        stage('Nightly full evaluation') {
            when {
                allOf {
                    expression { return params.DELIVERY_MODE == 'release' }
                    triggeredBy 'TimerTrigger'
                }
            }
            steps {
                dir('source') {
                    withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                        sh 'python3 -m ci.delivery.nightly --revision "$RELEASE_SHA" --build-number "$BUILD_NUMBER" --report ../$ARTIFACT_DIR/nightly-evaluation.json'
                    }
                }
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: "delivery-${env.BUILD_NUMBER}/*", allowEmptyArchive: true
        }
    }
}
